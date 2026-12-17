from uuid import UUID

from pydantic import BaseModel

# The chat response is a plain-text stream, so a failure after the 200 has gone
# out is sent in-band: this marker, then a user-facing message. The client splits
# on it; ASCII record separator never shows up in model output.
STREAM_ERROR_MARKER = "\x1e"


class ChatRequest(BaseModel):
    question: str
    document_id: UUID | None = None
