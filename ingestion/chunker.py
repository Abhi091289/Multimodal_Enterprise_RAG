from typing import List
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from loguru import logger

from config import get_settings

settings = get_settings()


def chunk_documents(documents: List[Document]) -> List[Document]:
    """
    Split documents into semantic chunks while preserving metadata.
    Uses RecursiveCharacterTextSplitter with smart separators.
    """
    if not documents:
        return []

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        separators=["\n\n", "\n", ". ", "! ", "? ", " ", ""],
        length_function=len,
        is_separator_regex=False,
    )

    chunked_docs = []
    for doc in documents:
        # Skip very short documents
        if len(doc.page_content.strip()) < 50:
            continue

        # Table content: don't split, keep as single chunk
        if doc.metadata.get("content_type") == "table":
            doc.metadata["chunk_index"] = 0
            doc.metadata["total_chunks"] = 1
            chunked_docs.append(doc)
            continue

        # Split text content
        splits = text_splitter.split_text(doc.page_content)
        for i, chunk_text in enumerate(splits):
            if len(chunk_text.strip()) < 30:
                continue
            chunk_meta = {**doc.metadata, "chunk_index": i, "total_chunks": len(splits)}
            chunked_docs.append(Document(page_content=chunk_text.strip(), metadata=chunk_meta))

    logger.info(f"Chunked {len(documents)} docs → {len(chunked_docs)} chunks")
    return chunked_docs
