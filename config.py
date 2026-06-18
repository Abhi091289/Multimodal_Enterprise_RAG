from pydantic_settings import BaseSettings
from pydantic import Field
from functools import lru_cache
from pathlib import Path


class Settings(BaseSettings):
    # App
    app_name: str = "Enterprise RAG Knowledge Assistant"
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    debug: bool = True

    # Free API Keys
    groq_api_key: str = Field(..., env="GROQ_API_KEY")
    google_api_key: str = Field(..., env="GOOGLE_API_KEY")

    # JWT
    jwt_secret_key: str = Field(..., env="JWT_SECRET_KEY")
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    # LLM Models
    primary_llm: str = "llama-3.3-70b-versatile"
    utility_llm: str = "llama-3.1-8b-instant"
    longctx_llm: str = "gemini-1.5-flash"

    # Local Models
    embedding_model: str = "BAAI/bge-large-en-v1.5"
    vision_model: str = "llava:7b"
    ollama_base_url: str = "http://localhost:11434"
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # Vector Store
    chroma_persist_dir: str = "./data/chroma_db"
    chroma_collection_name: str = "rag_knowledge_base"

    # RAG
    chunk_size: int = 512
    chunk_overlap: int = 50
    retrieval_top_k: int = 15
    rerank_top_n: int = 5
    long_ctx_threshold: int = 60000

    # Files
    upload_dir: str = "./data/uploads"
    max_file_size_mb: int = 50

    # Eval
    golden_dataset_path: str = "./evaluation/golden_dataset.json"
    eval_results_path: str = "./evaluation/results"

    class Config:
        env_file = ".env"
        case_sensitive = False

    def ensure_dirs(self):
        Path(self.upload_dir).mkdir(parents=True, exist_ok=True)
        Path(self.chroma_persist_dir).mkdir(parents=True, exist_ok=True)
        Path(self.eval_results_path).mkdir(parents=True, exist_ok=True)


@lru_cache()
def get_settings() -> Settings:
    return Settings()
