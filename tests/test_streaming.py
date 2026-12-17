from uuid import uuid4

import pytest
from langchain_google_genai.chat_models import ChatGoogleGenerativeAIError

from app.core.exceptions import RateLimitError
from app.llm.streaming import stream_graph_events
from tests.provider_errors import provider_error


class FailingGraph:
    def __init__(self, error: Exception):
        self.error = error

    async def astream_events(self, *_args, **_kwargs):
        raise self.error
        yield  # makes this an async generator


async def drain(graph):
    return [token async for token in stream_graph_events(graph, {}, uuid4(), None)]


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
