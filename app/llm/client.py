from functools import lru_cache

from google.genai.errors import APIError
from langchain.chat_models import init_chat_model
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.core.config import settings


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


def is_rate_limited(exc: BaseException) -> bool:
    # langchain-google-genai wraps the SDK error, so the HTTP code sits on the cause.
    current: BaseException | None = exc
    while current is not None:
        if isinstance(current, APIError) and current.code == 429:
            return True
        current = current.__cause__ or current.__context__
    return False
