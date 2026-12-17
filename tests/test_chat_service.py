from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.core.exceptions import RateLimitError
from app.schema.chat import STREAM_ERROR_MARKER
from app.services import chat_service
from app.services.chat_service import ChatService


class FakeMessageRepo:
    def __init__(self):
        self.saved = []

    async def list_by_conversation(self, conversation_id):
        return []

    async def save(self, conversation_id, content, role):
        self.saved.append((content, role))


class FakeDocumentRepo:
    async def resolve_collection(self, document_id, user_id):
        return "collection"


async def collect_stream(monkeypatch, tokens, error):
    async def fake_events(*_args, **_kwargs):
        for token in tokens:
            yield token
        raise error

    monkeypatch.setattr(chat_service, "stream_graph_events", fake_events)
    monkeypatch.setattr(chat_service, "get_rag_graph", lambda: None)
    repo = FakeMessageRepo()
    service = ChatService(db=None, message_repo=repo, document_repo=FakeDocumentRepo())
    conversation = SimpleNamespace(id=uuid4(), title="t", document_id=None)
    stream = await service.stream_answer(conversation, "q", document_id=None)
    return [chunk async for chunk in stream], repo


@pytest.mark.asyncio
async def test_domain_error_message_is_reported_in_band(monkeypatch):
    chunks, _ = await collect_stream(monkeypatch, [], RateLimitError("Limit reached."))
    assert chunks == [STREAM_ERROR_MARKER + "Limit reached."]


@pytest.mark.asyncio
async def test_unexpected_error_does_not_leak_its_details(monkeypatch):
    chunks, _ = await collect_stream(monkeypatch, [], RuntimeError("db password=secret"))
    assert chunks[-1].startswith(STREAM_ERROR_MARKER)
    assert "secret" not in chunks[-1]


@pytest.mark.asyncio
async def test_partial_answer_is_kept_but_error_marker_is_not_saved(monkeypatch):
    chunks, repo = await collect_stream(monkeypatch, ["Hel", "lo"], RuntimeError("cut"))
    assert chunks[:2] == ["Hel", "lo"]
    assert chunks[2].startswith(STREAM_ERROR_MARKER)
    assert repo.saved == [("q", "user"), ("Hello", "assistant")]
