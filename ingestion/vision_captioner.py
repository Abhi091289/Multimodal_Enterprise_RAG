import base64
import io
from typing import Dict, Any, Optional
from loguru import logger

import httpx
from PIL import Image

from config import get_settings

settings = get_settings()

CAPTION_PROMPT = """You are analyzing an image extracted from a document.
Describe this image in detail including:
- What type of visual it is (chart, diagram, table, photo, screenshot, etc.)
- All visible text, labels, numbers, and data points
- The main message or insight conveyed
- Any trends, patterns, or notable features

Be thorough — your description will be used for semantic search."""


def caption_image(image_data: Dict[str, Any]) -> Optional[str]:
    """
    Generate a text caption for an image using LLaVA via Ollama.
    Falls back to a basic description if Ollama is unavailable.
    """
    try:
        img_bytes = image_data.get("image_bytes", b"")
        if not img_bytes:
            return None

        # Convert to base64
        img_b64 = base64.b64encode(img_bytes).decode("utf-8")

        # Call Ollama LLaVA
        response = httpx.post(
            f"{settings.ollama_base_url}/api/generate",
            json={
                "model": settings.vision_model,
                "prompt": CAPTION_PROMPT,
                "images": [img_b64],
                "stream": False,
                "options": {"temperature": 0.1, "num_predict": 512},
            },
            timeout=120.0,
        )

        if response.status_code == 200:
            caption = response.json().get("response", "").strip()
            logger.debug(f"Captioned image from {image_data.get('source')}, page {image_data.get('page')}")
            return caption
        else:
            logger.warning(f"Ollama returned {response.status_code}, using fallback caption")
            return _fallback_caption(image_data)

    except httpx.ConnectError:
        logger.warning("Ollama not running. Start with: ollama serve — using fallback caption")
        return _fallback_caption(image_data)
    except Exception as e:
        logger.error(f"Vision captioning error: {e}")
        return _fallback_caption(image_data)


def caption_image_gemini(image_data: Dict[str, Any]) -> Optional[str]:
    """
    Alternative: caption using Google Gemini free API (no Ollama needed).
    Use this if you don't want to run Ollama locally.
    """
    try:
        import google.generativeai as genai
        from PIL import Image

        genai.configure(api_key=settings.google_api_key)
        model = genai.GenerativeModel("gemini-1.5-flash")

        img_bytes = image_data.get("image_bytes", b"")
        image = Image.open(io.BytesIO(img_bytes))

        response = model.generate_content([CAPTION_PROMPT, image])
        return response.text.strip()

    except Exception as e:
        logger.error(f"Gemini vision error: {e}")
        return _fallback_caption(image_data)


def _fallback_caption(image_data: Dict[str, Any]) -> str:
    """Basic fallback when vision model is unavailable."""
    source = image_data.get("source", "unknown")
    page = image_data.get("page", "?")
    return f"[Image extracted from {source}, page {page}. Vision model unavailable for detailed description.]"


def get_image_dimensions(img_bytes: bytes) -> tuple:
    """Get image width and height."""
    try:
        img = Image.open(io.BytesIO(img_bytes))
        return img.size  # (width, height)
    except Exception:
        return (0, 0)
