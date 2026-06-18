from typing import List, Optional
from functools import lru_cache
from loguru import logger

from langchain_huggingface import HuggingFaceEmbeddings
from config import get_settings

settings = get_settings()


@lru_cache(maxsize=1)
def get_text_embeddings() -> HuggingFaceEmbeddings:
    """
    Load BGE-Large embedding model (local, free, ~1.3GB download on first run).
    Cached so the model only loads once per process.
    """
    logger.info(f"Loading embedding model: {settings.embedding_model}")
    embeddings = HuggingFaceEmbeddings(
        model_name=settings.embedding_model,
        model_kwargs={"device": "cpu"},
        encode_kwargs={
            "normalize_embeddings": True,  # Required for BGE models
            "batch_size": 32,
        },
    )
    logger.info("Text embedding model loaded")
    return embeddings


def embed_texts(texts: List[str]) -> List[List[float]]:
    """Embed a list of text strings."""
    embedder = get_text_embeddings()
    return embedder.embed_documents(texts)


def embed_query(query: str) -> List[float]:
    """Embed a single query string."""
    # BGE models work better with a query prefix
    prefixed = f"Represent this sentence for searching relevant passages: {query}"
    embedder = get_text_embeddings()
    return embedder.embed_query(prefixed)


class CLIPEmbedder:
    """
    Multi-modal embedder using CLIP (local, free).
    Embeds both text and images into the same vector space.
    """

    def __init__(self):
        self._model = None
        self._processor = None

    def _load(self):
        if self._model is None:
            logger.info("Loading CLIP model (openai/clip-vit-base-patch32)...")
            from transformers import CLIPModel, CLIPProcessor
            self._model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
            self._processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
            logger.info("CLIP model loaded")

    def embed_image_bytes(self, image_bytes: bytes) -> Optional[List[float]]:
        """Embed image bytes into a 512-dim vector."""
        try:
            import torch
            from PIL import Image
            import io

            self._load()
            image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
            inputs = self._processor(images=image, return_tensors="pt")
            with torch.no_grad():
                features = self._model.get_image_features(**inputs)
                features = features / features.norm(dim=-1, keepdim=True)  # normalize
            return features[0].tolist()
        except Exception as e:
            logger.error(f"CLIP image embedding error: {e}")
            return None

    def embed_text(self, text: str) -> Optional[List[float]]:
        """Embed text into CLIP vector space (for cross-modal retrieval)."""
        try:
            import torch
            self._load()
            inputs = self._processor(
                text=[text[:77]],  # CLIP max token limit
                return_tensors="pt",
                padding=True,
                truncation=True,
            )
            with torch.no_grad():
                features = self._model.get_text_features(**inputs)
                features = features / features.norm(dim=-1, keepdim=True)
            return features[0].tolist()
        except Exception as e:
            logger.error(f"CLIP text embedding error: {e}")
            return None


# Singleton CLIP embedder
_clip_embedder: Optional[CLIPEmbedder] = None


def get_clip_embedder() -> CLIPEmbedder:
    global _clip_embedder
    if _clip_embedder is None:
        _clip_embedder = CLIPEmbedder()
    return _clip_embedder
