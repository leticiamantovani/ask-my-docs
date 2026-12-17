from collections.abc import Iterable, Iterator

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import settings
from app.ingestion.loader import Page

MIN_CHUNK_RATIO = 1 / 2


def split_text(text: str, chunk_size: int = 500, chunk_overlap: int = 50) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    return [Document(page_content=t) for t in splitter.split_text(text)]


class _Marks:
    """Values that take effect at a buffer offset and hold until the next one."""

    def __init__(self) -> None:
        self._marks: list[tuple[int, object]] = []

    def add(self, offset: int, value: object) -> None:
        self._marks.append((offset, value))

    def at(self, offset: int) -> object | None:
        current = None
        for start, value in self._marks:
            if start > offset:
                break
            current = value
        return current

    def cut(self, offset: int) -> None:
        """Re-base onto buffer[offset:], keeping whatever was in effect there."""
        in_effect = self.at(offset)
        kept = [(start - offset, value) for start, value in self._marks if start > offset]
        self._marks = ([(0, in_effect)] if in_effect is not None else []) + kept

    def offsets(self) -> list[int]:
        """Where a new value begins, past the start of the buffer."""
        return [start for start, _ in self._marks if start > 0]


def iter_chunks(
    pages: Iterable[Page],
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
    buffer_chars: int | None = None,
) -> Iterator[Document]:
    """Split a stream of pages into chunks without materialising the document.

    Pages are accumulated into a small buffer before splitting so a chunk is
    never cut short at a page boundary: the trailing piece is carried over into
    the next buffer instead of being emitted. Peak memory is buffer_chars,
    independent of how many pages arrive.

    Headings are hard boundaries: a chunk never spans two sections, so a
    section's title opens the chunk that holds its content instead of
    trailing the previous one. Without detected headings this is plain
    size-based splitting.

    Each chunk records the page and section it starts in, plus its position
    in the document, so answers can cite it and neighbours can be fetched.
    """
    chunk_size = chunk_size or settings.chunk_size
    chunk_overlap = settings.chunk_overlap if chunk_overlap is None else chunk_overlap
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size, chunk_overlap=chunk_overlap, add_start_index=True
    )
    limit = buffer_chars if buffer_chars is not None else chunk_size * 20
    # Below this a chunk is a handful of keywords: its embedding is so focused
    # that it outranks the chunk holding the actual answer. A section this
    # short joins the one after it, and a sliver left at the end of a section
    # folds back into the chunk before it.
    min_chunk = int(chunk_size * MIN_CHUNK_RATIO)
    buffer = ""
    page_marks, section_marks = _Marks(), _Marks()
    index = 0

    def sections() -> list[tuple[int, int]]:
        spans, start = [], 0
        for boundary in section_marks.offsets():
            if boundary - start >= min_chunk:
                spans.append((start, boundary))
                start = boundary
        spans.append((start, len(buffer)))
        return spans

    def split(start: int, end: int) -> list[Document]:
        docs = splitter.create_documents([buffer[start:end]])
        for doc in docs:
            doc.metadata["start_index"] = start + max(doc.metadata["start_index"], 0)
        if len(docs) > 1 and len(docs[-1].page_content) < min_chunk:
            tail_start = docs[-2].metadata["start_index"]
            docs[-2:] = [
                Document(
                    page_content=buffer[tail_start:end].strip(),
                    metadata={"start_index": tail_start},
                )
            ]
        return docs

    def chunk(doc: Document) -> Document:
        start = doc.metadata["start_index"]
        metadata = {"chunk_index": index, "page": page_marks.at(start)}
        section = section_marks.at(start)
        if section is not None:
            metadata["section"] = section
        return Document(page_content=doc.page_content, metadata=metadata)

    for page in pages:
        page_marks.add(len(buffer), page.number)
        for offset, heading in page.headings:
            section_marks.add(len(buffer) + offset, heading)
        buffer += page.text + "\n"
        if len(buffer) < limit:
            continue

        # Every section but the last is closed by the heading after it; the
        # last may continue on the next page, so its tail is carried over.
        *closed, (open_start, open_end) = sections()
        for start, end in closed:
            for doc in split(start, end):
                yield chunk(doc)
                index += 1
        docs = split(open_start, open_end)
        for doc in docs[:-1]:
            yield chunk(doc)
            index += 1
        cut = docs[-1].metadata["start_index"] if docs else len(buffer)
        buffer = buffer[cut:]
        page_marks.cut(cut)
        section_marks.cut(cut)

    for start, end in sections():
        for doc in split(start, end):
            yield chunk(doc)
            index += 1
