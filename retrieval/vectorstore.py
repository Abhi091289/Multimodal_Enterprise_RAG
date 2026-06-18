from functools import lru_cache
from loguru import logger

import chromadb
from langchain_chroma import Chroma

from ingestion.embedder import get_text_embeddings
from config import get_settings

settings = get_settings()


@lru_cache(maxsize=1)
def get_vectorstore() -> Chroma:
    """
    Initialize and return a persistent ChromaDB vector store.
    Uses BGE-Large embeddings (free, local).
    Cached so the DB is only opened once per process.
    """
    settings.ensure_dirs()
    logger.info(f"Connecting to ChromaDB at: {settings.chroma_persist_dir}")

    embeddings = get_text_embeddings()
    vectorstore = Chroma(
        collection_name=settings.chroma_collection_name,
        embedding_function=embeddings,
        persist_directory=settings.chroma_persist_dir,
    )

    count = vectorstore._collection.count()
    logger.info(f"ChromaDB ready — {count} vectors in collection")
    return vectorstore


def get_collection_stats() -> dict:
    """Return basic stats about the vector store."""
    try:
        vs = get_vectorstore()
        collection = vs._collection
        count = collection.count()

        # Get unique sources
        results = collection.get(include=["metadatas"])
        sources = set()
        departments = set()
        for meta in results.get("metadatas", []):
            if meta:
                sources.add(meta.get("source", ""))
                departments.add(meta.get("department", ""))

        return {
            "total_chunks": count,
            "unique_documents": len(sources),
            "departments": list(departments - {""}),
        }
    except Exception as e:
        logger.error(f"Stats error: {e}")
        return {"total_chunks": 0, "unique_documents": 0, "departments": []}
