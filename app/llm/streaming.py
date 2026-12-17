from collections.abc import AsyncIterator
from uuid import UUID

from app.llm.client import translate_provider_errors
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

    with translate_provider_errors():
        async for event in graph.astream_events(initial_state, config, version="v2"):
            if event["event"] == "on_chat_model_stream":
                # Gemini 3 sends content as a list of blocks, not a string;
                # .text joins the text blocks and drops reasoning ones.
                token = event["data"]["chunk"].text
                if token:
                    yield token
