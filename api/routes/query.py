import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from loguru import logger

from auth.rbac import require_permission, get_current_user
from auth.models import TokenData
from generation.rag_chain import RAGChain
from config import get_settings

settings = get_settings()
router = APIRouter(prefix="/api/query", tags=["query"])

# Per-user RAG chains with conversation memory
_USER_CHAINS: dict = {}


def _get_user_chain(user_id: str) -> RAGChain:
    if user_id not in _USER_CHAINS:
        _USER_CHAINS[user_id] = RAGChain()
    return _USER_CHAINS[user_id]


class QueryRequest(BaseModel):
    question: str
    stream: bool = True


class QueryResponse(BaseModel):
    answer: str
    sources: list
    query_type: str
    num_chunks_retrieved: int


@router.post("/", response_model=QueryResponse)
async def query(
    request: QueryRequest,
    current_user: TokenData = Depends(require_permission("query")),
):
    """
    Non-streaming RAG query. Returns complete answer with sources.
    Use stream=true and /stream endpoint for real-time token streaming.
    """
    chain = _get_user_chain(current_user.user_id)
    try:
        response = chain.query(
            question=request.question,
            user_departments=current_user.departments,
            user_role=current_user.role.value,
        )
        return QueryResponse(
            answer=response.answer,
            sources=response.sources,
            query_type=response.query_type,
            num_chunks_retrieved=response.num_chunks_retrieved,
        )
    except Exception as e:
        logger.error(f"Query error for user {current_user.username}: {e}")
        raise HTTPException(status_code=500, detail="Query processing failed")


@router.post("/stream")
async def query_stream(
    request: QueryRequest,
    current_user: TokenData = Depends(require_permission("query")),
):
    """
    Streaming RAG query using Server-Sent Events (SSE).
    Frontend reads tokens in real-time as they arrive.
    """
    chain = _get_user_chain(current_user.user_id)

    async def event_generator():
        try:
            async for token in chain.query_stream(
                question=request.question,
                user_departments=current_user.departments,
                user_role=current_user.role.value,
            ):
                # Sources arrive as a special marker at the end
                if token.startswith("\n\n__SOURCES__"):
                    sources_json = token.replace("\n\n__SOURCES__", "")
                    yield f"data: {json.dumps({'type': 'sources', 'data': sources_json})}\n\n"
                else:
                    yield f"data: {json.dumps({'type': 'token', 'data': token})}\n\n"

            yield f"data: {json.dumps({'type': 'done'})}\n\n"

        except Exception as e:
            logger.error(f"Streaming error: {e}")
            yield f"data: {json.dumps({'type': 'error', 'data': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/clear-memory")
async def clear_memory(
    current_user: TokenData = Depends(require_permission("query")),
):
    """Clear conversation history for the current user."""
    chain = _get_user_chain(current_user.user_id)
    chain.clear_memory()
    return {"message": "Conversation history cleared"}
