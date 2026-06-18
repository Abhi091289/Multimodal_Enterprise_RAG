import asyncio
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable
from loguru import logger

from langchain_core.documents import Document

from ingestion.document_loader import load_document, SUPPORTED_EXTENSIONS
from ingestion.chunker import chunk_documents
from ingestion.vision_captioner import caption_image, caption_image_gemini
from ingestion.audio_transcriber import transcribe_to_document, SUPPORTED_AUDIO
from retrieval.vectorstore import get_vectorstore
from config import get_settings

settings = get_settings()


class IngestionPipeline:
    """
    Orchestrates the full document ingestion flow:
    Load → Caption Images → Chunk → Embed → Store
    """

    def __init__(self, use_gemini_vision: bool = False):
        """
        Args:
            use_gemini_vision: If True, use Gemini API for image captioning
                               instead of local Ollama LLaVA.
        """
        self.use_gemini_vision = use_gemini_vision
        self.vectorstore = get_vectorstore()

    def ingest_file(
        self,
        file_path: str,
        department: str = "public",
        progress_callback: Optional[Callable[[str, int], None]] = None,
    ) -> Dict[str, Any]:
        """
        Ingest a single file into the vector store.

        Args:
            file_path: Path to the file
            department: Department tag for RBAC filtering
            progress_callback: Optional fn(stage: str, progress: int)

        Returns:
            Summary dict with counts
        """
        path = Path(file_path)
        ext = path.suffix.lower()
        result = {"source": path.name, "text_chunks": 0, "image_chunks": 0, "status": "ok"}

        def _progress(stage: str, pct: int):
            if progress_callback:
                progress_callback(stage, pct)
            logger.info(f"[{path.name}] {stage} ({pct}%)")

        try:
            # ── Step 1: Audio transcription ───────────────────────
            if ext in SUPPORTED_AUDIO:
                _progress("transcribing", 10)
                doc_data = transcribe_to_document(file_path, department=department)
                documents = [Document(
                    page_content=doc_data["page_content"],
                    metadata={**doc_data["metadata"], "department": department},
                )]
                images = []

            # ── Step 1 (alt): Document loading ────────────────────
            elif ext in SUPPORTED_EXTENSIONS:
                _progress("parsing", 10)
                documents, images = load_document(file_path)
                # Tag department on all docs
                for doc in documents:
                    doc.metadata["department"] = department
            else:
                raise ValueError(f"Unsupported file type: {ext}")

            # ── Step 2: Caption images ─────────────────────────────
            _progress("captioning_images", 30)
            image_documents = []
            for i, img_data in enumerate(images):
                img_data["department"] = department

                # Skip tiny images (likely icons/decorations)
                from ingestion.vision_captioner import get_image_dimensions
                w, h = get_image_dimensions(img_data.get("image_bytes", b""))
                if w < 100 or h < 100:
                    continue

                caption_fn = caption_image_gemini if self.use_gemini_vision else caption_image
                caption = caption_fn(img_data)

                if caption:
                    image_documents.append(Document(
                        page_content=caption,
                        metadata={
                            "source": img_data["source"],
                            "file_path": img_data["file_path"],
                            "page": img_data.get("page", 1),
                            "content_type": "image_caption",
                            "image_index": img_data.get("image_index", i),
                            "department": department,
                        }
                    ))

            _progress("chunking", 50)
            # ── Step 3: Chunk text documents ─────────────────────
            text_chunks = chunk_documents(documents)
            all_chunks = text_chunks + image_documents

            if not all_chunks:
                logger.warning(f"No chunks extracted from {path.name}")
                result["status"] = "empty"
                return result

            # ── Step 4: Store in vector DB ────────────────────────
            _progress("embedding", 70)
            self.vectorstore.add_documents(all_chunks)
            _progress("done", 100)

            result["text_chunks"] = len(text_chunks)
            result["image_chunks"] = len(image_documents)
            logger.success(
                f"Ingested {path.name}: {len(text_chunks)} text chunks, "
                f"{len(image_documents)} image caption chunks"
            )

        except Exception as e:
            logger.error(f"Ingestion failed for {path.name}: {e}")
            result["status"] = "error"
            result["error"] = str(e)

        return result

    def ingest_directory(self, dir_path: str, department: str = "public") -> List[Dict]:
        """Ingest all supported files in a directory."""
        all_supported = SUPPORTED_EXTENSIONS | SUPPORTED_AUDIO
        files = [f for f in Path(dir_path).iterdir() if f.suffix.lower() in all_supported]
        logger.info(f"Found {len(files)} files to ingest from {dir_path}")
        return [self.ingest_file(str(f), department=department) for f in files]

    def delete_document(self, source_name: str) -> bool:
        """Remove all chunks from a source document."""
        try:
            collection = self.vectorstore._collection
            results = collection.get(where={"source": source_name})
            if results["ids"]:
                collection.delete(ids=results["ids"])
                logger.info(f"Deleted {len(results['ids'])} chunks for {source_name}")
                return True
            return False
        except Exception as e:
            logger.error(f"Delete error: {e}")
            return False

    def list_documents(self) -> List[Dict[str, Any]]:
        """List all unique source documents in the vector store."""
        try:
            collection = self.vectorstore._collection
            results = collection.get(include=["metadatas"])
            seen = {}
            for meta in results.get("metadatas", []):
                src = meta.get("source", "unknown")
                if src not in seen:
                    seen[src] = {
                        "source": src,
                        "department": meta.get("department", "public"),
                        "chunk_count": 0,
                    }
                seen[src]["chunk_count"] += 1
            return list(seen.values())
        except Exception as e:
            logger.error(f"List documents error: {e}")
            return []
