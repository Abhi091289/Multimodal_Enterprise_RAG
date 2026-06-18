from typing import List
from functools import lru_cache
from loguru import logger

from langchain_core.documents import Document
from config import get_settings

settings = get_settings()


@lru_cache(maxsize=1)
def _load_cross_encoder():
    """Load the CrossEncoder model once and cache it."""
    from sentence_transformers import CrossEncoder
    logger.info(f"Loading reranker: {settings.reranker_model}")
    model = CrossEncoder(settings.reranker_model, max_length=512)
    logger.info("Reranker loaded")
    return model


def rerank_documents(
    query: str,
    documents: List[Document],
    top_n: int = None,
) -> List[Document]:
    """
    Rerank retrieved documents using a CrossEncoder model.
    CrossEncoders score query+doc pairs together for higher precision.

    Args:
        query: The user's question
        documents: Top-K docs from vector retrieval
        top_n: Number of docs to return after reranking

    Returns:
        Reranked documents with scores in metadata
    """
    if not documents:
        return []

    top_n = top_n or settings.rerank_top_n

    try:
        model = _load_cross_encoder()
        pairs = [(query, doc.page_content) for doc in documents]
        scores = model.predict(pairs)

        # Attach scores to documents
        scored_docs = []
        for doc, score in zip(documents, scores):
            doc_copy = Document(
                page_content=doc.page_content,
                metadata={**doc.metadata, "rerank_score": float(score)},
            )
            scored_docs.append((float(score), doc_copy))

        # Sort by score descending, return top N
        scored_docs.sort(key=lambda x: x[0], reverse=True)
        result = [doc for _, doc in scored_docs[:top_n]]

        logger.debug(
            f"Reranked {len(documents)} docs → top {len(result)} "
            f"(scores: {[round(s, 3) for s, _ in scored_docs[:top_n]]})"
        )
        return result

    except Exception as e:
        logger.error(f"Reranking failed: {e}. Returning original order.")
        return documents[:top_n]
