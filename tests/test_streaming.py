from uuid import uuid4

import pytest
from langchain_core.messages import AIMessageChunk
from langchain_google_genai.chat_models import ChatGoogleGenerativeAIError

from app.core.exceptions import RateLimitError
from app.llm.streaming import stream_graph_events
from tests.provider_errors import provider_error


class StreamingGraph:
    def __init__(self, contents: list):
        self.contents = contents

    async def astream_events(self, *_args, **_kwargs):
        for content in self.contents:
            chunk = AIMessageChunk(content=content)
            yield {"event": "on_chat_model_stream", "data": {"chunk": chunk}}


class FailingGraph:
    def __init__(self, error: Exception):
        self.error = error

    async def astream_events(self, *_args, **_kwargs):
        raise self.error
        yield  # makes this an async generator


async def drain(graph):
    return [token async for token in stream_graph_events(graph, {}, uuid4(), None)]


@pytest.mark.asyncio
async def test_block_list_content_is_streamed_as_text():
    """Gemini 3 sends content as a list of blocks; the response body needs plain strings."""
    graph = StreamingGraph([
        [{"type": "thinking", "thinking": "planning..."}],
        [{"type": "text", "text": "Hel"}],
        [{"type": "text", "text": "lo", "extras": {"signature": "abc"}}],
    ])
    assert await drain(graph) == ["Hel", "lo"]


@pytest.mark.asyncio
async def test_string_content_still_streams():
    assert await drain(StreamingGraph(["Hel", "lo"])) == ["Hel", "lo"]


@pytest.mark.asyncio
async def test_provider_429_becomes_rate_limit_error():
    with pytest.raises(RateLimitError, match="usage limit"):
        await drain(FailingGraph(provider_error(429)))


@pytest.mark.asyncio
async def test_other_provider_errors_pass_through_unchanged():
    error = provider_error(500)
    with pytest.raises(ChatGoogleGenerativeAIError) as raised:
        await drain(FailingGraph(error))
    assert raised.value is error
