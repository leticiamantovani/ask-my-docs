from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from google.genai.errors import APIError
from langchain.chat_models import init_chat_model
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.core.config import settings
from app.core.exceptions import RateLimitError


@lru_cache(maxsize=1)
def get_embeddings() -> GoogleGenerativeAIEmbeddings:
    return GoogleGenerativeAIEmbeddings(
        model=settings.embedding_model,
        task_type="retrieval_document",
        output_dimensionality=768,
    )


@lru_cache(maxsize=1)
def get_model():
    # The SDK default is 6 attempts with exponential backoff, which on a 429
    # keeps the user staring at a spinner long before the error reaches them.
    return init_chat_model(settings.chat_model, model_provider="google_genai", max_retries=2)


@contextmanager
def translate_provider_errors() -> Iterator[None]:
    """Turn the provider's quota errors into RateLimitError; anything else passes through."""
    try:
        yield
    except Exception as exc:
        if _is_rate_limited(exc):
            raise RateLimitError(
                "The AI usage limit was reached. Please try again in a few minutes."
            ) from exc
        raise


def is_provider_error(exc: BaseException) -> bool:
    """True when the failure came from the provider's API (bad key, 5xx, ...)."""
    return _provider_api_error(exc) is not None


def _is_rate_limited(exc: BaseException) -> bool:
    api_error = _provider_api_error(exc)
    return api_error is not None and api_error.code == 429


def _provider_api_error(exc: BaseException) -> APIError | None:
    # langchain-google-genai wraps the SDK error, so the HTTP code sits on the cause.
    current: BaseException | None = exc
    while current is not None:
        if isinstance(current, APIError):
            return current
        current = current.__cause__ or current.__context__
    return None
