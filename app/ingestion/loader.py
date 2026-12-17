import os
import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from typing import BinaryIO

from pypdf import PdfReader

from app.core.config import settings
from app.core.exceptions import ValidationError

PDF_MAGIC = b"%PDF-"

# A run of text this much larger than the page's body text reads as a heading.
HEADING_SCALE = 1.2
MAX_HEADING_CHARS = 80

_SPACES = re.compile(r"[ \t]+")


@dataclass(frozen=True)
class Page:
    number: int  # 1-based
    text: str
    headings: tuple[tuple[int, str], ...] = ()  # (offset into text, heading)


def stream_size(stream: BinaryIO) -> int:
    """Size of an already-buffered upload, without reading it into memory."""
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(0)
    return size


def validate_pdf_header(stream: BinaryIO) -> None:
    """Reject non-PDF payloads before handing the stream to pypdf.

    The dropzone's accept filter is UX only - anything can POST to /upload.
    """
    stream.seek(0)
    header = stream.read(len(PDF_MAGIC))
    stream.seek(0)
    if header != PDF_MAGIC:
        raise ValidationError("File is not a PDF.")


def clean_text(text: str) -> str:
    """Drop extraction noise before it reaches the index.

    Layouts leave lines with no words at all (column separators come out as
    ":"), runs of spaces and trailing whitespace; each costs chunk space and
    pulls embeddings toward nothing.
    """
    lines = (_SPACES.sub(" ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if any(ch.isalnum() for ch in line))


def iter_pdf_pages(stream: BinaryIO) -> Iterator[Page]:
    """Yield one page at a time, never holding the whole document.

    Starlette has already spooled the upload to a temp file on disk, so pypdf
    reads from there and peak memory tracks a single page, not the file size.
    """
    reader = PdfReader(stream)

    page_count = len(reader.pages)
    if page_count > settings.max_pdf_pages:
        raise ValidationError(
            f"PDF has {page_count} pages; the limit is {settings.max_pdf_pages}."
        )

    extracted = 0
    for number, page in enumerate(reader.pages, 1):
        raw, headings = _read_page(page)
        extracted += len(raw)
        # A few MB of compressed PDF can expand into hundreds of MB of text,
        # so the byte limit alone does not bound what we hold here.
        if extracted > settings.max_pdf_chars:
            raise ValidationError(
                "PDF text content exceeds the maximum supported size."
            )
        text = clean_text(raw)
        yield Page(number=number, text=text, headings=_locate(text, headings))


def _read_page(page) -> tuple[str, list[str]]:
    """Extract the page text plus the runs set noticeably larger than its body."""
    runs: list[tuple[str, float]] = []

    def visit(text, cm, tm, font_dict, font_size):
        text = " ".join(text.split())
        if text:
            # tm scales the nominal size; the product is what a reader sees.
            runs.append((text, round(font_size * (abs(tm[0]) or 1), 1)))

    raw = page.extract_text(visitor_text=visit) or ""
    if not runs:
        return raw, []

    weight: Counter[float] = Counter()
    for text, size in runs:
        weight[size] += len(text)
    body = weight.most_common(1)[0][0]
    headings = [
        text
        for text, size in runs
        if size >= body * HEADING_SCALE
        and len(text) <= MAX_HEADING_CHARS
        and any(ch.isalpha() for ch in text)
    ]
    return raw, headings


def _locate(text: str, headings: list[str]) -> tuple[tuple[int, str], ...]:
    """Find each heading in the cleaned text, in order; skip any that moved."""
    found: list[tuple[int, str]] = []
    cursor = 0
    for heading in headings:
        at = text.find(heading, cursor)
        if at >= 0:
            found.append((at, heading))
            cursor = at + len(heading)
    return tuple(found)
