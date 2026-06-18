import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from loguru import logger

from api.routes.auth import router as auth_router
from api.routes.ingest import router as ingest_router
from api.routes.query import router as query_router
from api.routes.admin import router as admin_router
from config import get_settings

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown logic."""
    logger.info("=" * 60)
    logger.info(f"  {settings.app_name}")
    logger.info(f"  Environment : {settings.app_env}")
    logger.info("=" * 60)

    # Ensure required directories exist
    settings.ensure_dirs()

    # Pre-warm the embedding model so first query isn't slow
    logger.info("Pre-warming embedding model...")
    try:
        from ingestion.embedder import get_text_embeddings
        get_text_embeddings()
        logger.success("Embedding model ready")
    except Exception as e:
        logger.warning(f"Could not pre-warm embeddings: {e}")

    # Pre-warm reranker
    logger.info("Pre-warming reranker...")
    try:
        from retrieval.reranker import _load_cross_encoder
        _load_cross_encoder()
        logger.success("Reranker ready")
    except Exception as e:
        logger.warning(f"Could not pre-warm reranker: {e}")

    logger.success("Server startup complete")
    yield
    logger.info("Server shutting down...")


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "Enterprise Multi-Modal RAG Knowledge Assistant — "
        "100% free model stack: Groq, Gemini, BGE, CLIP, LLaVA, ChromaDB"
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ──────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────
app.include_router(auth_router)
app.include_router(ingest_router)
app.include_router(query_router)
app.include_router(admin_router)


# ── Health check ─────────────────────────────────────────
@app.get("/health", tags=["health"])
async def health():
    return {
        "status": "ok",
        "app": settings.app_name,
        "env": settings.app_env,
        "models": {
            "primary_llm": settings.primary_llm,
            "embedding": settings.embedding_model,
            "reranker": settings.reranker_model,
            "vision": settings.vision_model,
        },
    }


@app.get("/", tags=["health"])
async def root():
    return JSONResponse({
        "message": f"Welcome to {settings.app_name}",
        "docs": "/docs",
        "health": "/health",
        "default_users": {
            "admin": {"username": "admin", "password": "admin123"},
            "editor": {"username": "alice", "password": "user123"},
            "viewer": {"username": "bob", "password": "user123"},
        },
    })


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.debug,
        log_level="info",
    )
