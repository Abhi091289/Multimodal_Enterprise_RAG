from functools import lru_cache
from loguru import logger

from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI

from config import get_settings

settings = get_settings()

# ── Groq base URL (OpenAI-compatible) ─────────────────────
GROQ_BASE_URL = "https://api.groq.com/openai/v1"


@lru_cache(maxsize=1)
def get_primary_llm() -> ChatOpenAI:
    """
    Primary LLM: Llama 3.3 70B via Groq (free API).
    Fast, high-quality, OpenAI-compatible interface.
    """
    logger.info(f"Initializing primary LLM: {settings.primary_llm} via Groq")
    return ChatOpenAI(
        model=settings.primary_llm,
        base_url=GROQ_BASE_URL,
        api_key=settings.groq_api_key,
        temperature=0.1,
        streaming=True,
        max_tokens=2048,
    )


@lru_cache(maxsize=1)
def get_longctx_llm() -> ChatGoogleGenerativeAI:
    """
    Long-context LLM: Gemini 1.5 Flash (free API, 1M token context).
    Used when retrieved context exceeds LONG_CTX_THRESHOLD tokens.
    """
    logger.info(f"Initializing long-context LLM: {settings.longctx_llm} via Gemini")
    return ChatGoogleGenerativeAI(
        model=settings.longctx_llm,
        google_api_key=settings.google_api_key,
        temperature=0.1,
        streaming=True,
        max_output_tokens=2048,
    )


@lru_cache(maxsize=1)
def get_utility_llm() -> ChatOpenAI:
    """
    Utility LLM: Llama 3.1 8B via Groq (free, fast).
    Used for RAGAS judging, routing decisions, training data generation.
    """
    logger.info(f"Initializing utility LLM: {settings.utility_llm} via Groq")
    return ChatOpenAI(
        model=settings.utility_llm,
        base_url=GROQ_BASE_URL,
        api_key=settings.groq_api_key,
        temperature=0.0,
        streaming=False,
        max_tokens=1024,
    )


def select_llm(context_length: int):
    """
    Auto-select the appropriate LLM based on context length.
    Routes to Gemini for very long contexts to avoid truncation.
    """
    if context_length > settings.long_ctx_threshold:
        logger.debug(f"Context {context_length} chars > threshold, using long-context LLM")
        return get_longctx_llm()
    return get_primary_llm()
