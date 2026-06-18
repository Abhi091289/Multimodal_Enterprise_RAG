from typing import List, Dict, Optional, Any
from loguru import logger

from langchain_core.documents import Document

from retrieval.vectorstore import get_vectorstore
from retrieval.reranker import rerank_documents
from config import get_settings

settings = get_settings()


def retrieve_documents(
    query: str,
    user_departments: Optional[List[str]] = None,
    user_role: str = "viewer",
    top_k: int = None,
    rerank: bool = True,
) -> List[Document]:
    """
    Retrieve relevant documents for a query with RBAC department filtering.

    Args:
        query: User's question
        user_departments: Departments the user has access to (from JWT)
        user_role: User's role (admin sees everything)
        top_k: Number of candidates to retrieve before reranking
        rerank: Whether to apply CrossEncoder reranking

    Returns:
        Reranked, filtered list of relevant documents
    """
    top_k = top_k or settings.retrieval_top_k
    vectorstore = get_vectorstore()

    # Build metadata filter for RBAC
    where_filter = _build_department_filter(user_departments, user_role)

    try:
        if where_filter:
            results = vectorstore.similarity_search(
                query, k=top_k, filter=where_filter
            )
        else:
            results = vectorstore.similarity_search(query, k=top_k)

        logger.debug(f"Retrieved {len(results)} docs for query: '{query[:60]}...'")

        if rerank and len(results) > 1:
            results = rerank_documents(query, results)

        return results

    except Exception as e:
        logger.error(f"Retrieval error: {e}")
        return []


def retrieve_with_scores(
    query: str,
    user_departments: Optional[List[str]] = None,
    user_role: str = "viewer",
    top_k: int = None,
) -> List[tuple]:
    """
    Retrieve documents with similarity scores (for confidence indicators).
    Returns list of (Document, score) tuples.
    """
    top_k = top_k or settings.retrieval_top_k
    vectorstore = get_vectorstore()
    where_filter = _build_department_filter(user_departments, user_role)

    try:
        if where_filter:
            results = vectorstore.similarity_search_with_score(
                query, k=top_k, filter=where_filter
            )
        else:
            results = vectorstore.similarity_search_with_score(query, k=top_k)
        return results
    except Exception as e:
        logger.error(f"Retrieval with scores error: {e}")
        return []


def _build_department_filter(
    user_departments: Optional[List[str]],
    user_role: str,
) -> Optional[Dict[str, Any]]:
    """
    Build ChromaDB metadata filter for department-level access control.
    Admins see everything. Others only see their departments + public.
    """
    if user_role == "admin" or not user_departments:
        return None  # No filter — see all documents

    allowed = list(set(user_departments + ["public"]))

    if len(allowed) == 1:
        return {"department": {"$eq": allowed[0]}}
    else:
        return {"department": {"$in": allowed}}


def format_context(documents: List[Document]) -> str:
    """Format retrieved documents into a context string for the LLM prompt."""
    if not documents:
        return "No relevant documents found."

    parts = []
    for i, doc in enumerate(documents, 1):
        source = doc.metadata.get("source", "Unknown")
        page = doc.metadata.get("page", "")
        page_str = f", page {page}" if page else ""
        content_type = doc.metadata.get("content_type", "text")
        type_label = " [IMAGE DESCRIPTION]" if content_type == "image_caption" else ""

        parts.append(
            f"[Source {i}: {source}{page_str}{type_label}]\n{doc.page_content}"
        )

    return "\n\n---\n\n".join(parts)


def extract_sources(documents: List[Document]) -> List[Dict[str, Any]]:
    """Extract source citations from retrieved documents."""
    sources = []
    seen = set()

    for i, doc in enumerate(documents, 1):
        source = doc.metadata.get("source", "Unknown")
        page = doc.metadata.get("page", "")
        key = f"{source}:{page}"

        if key not in seen:
            seen.add(key)
            sources.append({
                "index": i,
                "source": source,
                "page": page,
                "department": doc.metadata.get("department", "public"),
                "content_type": doc.metadata.get("content_type", "text"),
                "rerank_score": doc.metadata.get("rerank_score"),
                "snippet": doc.page_content[:200] + "...",
            })

    return sources
