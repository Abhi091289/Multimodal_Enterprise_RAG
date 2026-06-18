import io
import fitz  # PyMuPDF
from pathlib import Path
from typing import List, Dict, Any, Tuple
from loguru import logger

from langchain_core.documents import Document


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".pptx", ".txt", ".html", ".md"}


def load_document(file_path: str) -> Tuple[List[Document], List[Dict[str, Any]]]:
    """
    Load a document and extract text + images.
    Returns (text_documents, image_data_list)
    """
    path = Path(file_path)
    ext = path.suffix.lower()

    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {ext}")

    logger.info(f"Loading document: {path.name}")

    if ext == ".pdf":
        return _load_pdf(file_path)
    elif ext in {".docx", ".pptx", ".txt", ".html", ".md"}:
        return _load_with_unstructured(file_path)
    else:
        raise ValueError(f"No loader for extension: {ext}")


def _load_pdf(file_path: str) -> Tuple[List[Document], List[Dict[str, Any]]]:
    """Load PDF extracting text per page and all embedded images."""
    documents = []
    images = []
    path = Path(file_path)

    try:
        pdf = fitz.open(file_path)
        for page_num in range(len(pdf)):
            page = pdf[page_num]
            text = page.get_text("text").strip()

            if text:
                documents.append(Document(
                    page_content=text,
                    metadata={
                        "source": path.name,
                        "file_path": str(file_path),
                        "page": page_num + 1,
                        "total_pages": len(pdf),
                        "content_type": "text",
                        "department": "public",
                    }
                ))

            # Extract images from page
            image_list = page.get_images(full=True)
            for img_idx, img in enumerate(image_list):
                xref = img[0]
                try:
                    base_img = pdf.extract_image(xref)
                    img_bytes = base_img["image"]
                    img_ext = base_img["ext"]

                    images.append({
                        "source": path.name,
                        "page": page_num + 1,
                        "image_index": img_idx,
                        "image_bytes": img_bytes,
                        "extension": img_ext,
                        "file_path": str(file_path),
                        "department": "public",
                    })
                except Exception as e:
                    logger.warning(f"Could not extract image {img_idx} from page {page_num}: {e}")

        pdf.close()
        logger.info(f"PDF loaded: {len(documents)} text pages, {len(images)} images")

    except Exception as e:
        logger.error(f"Error loading PDF {file_path}: {e}")
        raise

    return documents, images


def _load_with_unstructured(file_path: str) -> Tuple[List[Document], List[Dict[str, Any]]]:
    """Load DOCX, PPTX, TXT, HTML using Unstructured."""
    try:
        from unstructured.partition.auto import partition
        from unstructured.documents.elements import Table, Image as UnstructuredImage

        path = Path(file_path)
        elements = partition(filename=file_path, strategy="auto")

        documents = []
        images = []

        for i, element in enumerate(elements):
            content = str(element).strip()
            if not content:
                continue

            element_type = type(element).__name__
            metadata = {
                "source": path.name,
                "file_path": str(file_path),
                "element_index": i,
                "element_type": element_type,
                "content_type": "table" if isinstance(element, Table) else "text",
                "department": "public",
            }

            # Add page number if available
            if hasattr(element, "metadata") and hasattr(element.metadata, "page_number"):
                metadata["page"] = element.metadata.page_number

            documents.append(Document(page_content=content, metadata=metadata))

        logger.info(f"Loaded {len(documents)} elements from {path.name}")
        return documents, images

    except ImportError:
        logger.warning("Unstructured not installed, falling back to plain text")
        return _load_plain_text(file_path)


def _load_plain_text(file_path: str) -> Tuple[List[Document], List[Dict[str, Any]]]:
    """Fallback plain text loader."""
    path = Path(file_path)
    text = path.read_text(encoding="utf-8", errors="ignore")
    doc = Document(
        page_content=text,
        metadata={
            "source": path.name,
            "file_path": str(file_path),
            "content_type": "text",
            "department": "public",
        }
    )
    return [doc], []
