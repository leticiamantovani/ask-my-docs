from collections.abc import AsyncIterator
from uuid import UUID

from app.core.exceptions import RateLimitError
from app.llm.client import is_rate_limited
from app.rag.pipeline import RAGState


async def stream_graph_events(
    graph,
    initial_state: RAGState,
    run_id: UUID,
    user_id: str | None,
) -> AsyncIterator[str]:
    config = {
        "run_id": run_id,
        "run_name": "rag-chat",
        "metadata": {"user_id": user_id},
    }

    try:
        async for event in graph.astream_events(initial_state, config, version="v2"):
            if event["event"] == "on_chat_model_stream":
                token = event["data"]["chunk"].content
                if token:
                    yield token
    except Exception as exc:
        if is_rate_limited(exc):
            raise RateLimitError(
                "The AI usage limit was reached. Please try again in a few minutes."
            ) from exc
        raise
