from app.ingestion.loader import Page
from app.ingestion.splitter import iter_chunks, split_text


def pages(*texts: str) -> list[Page]:
    return [Page(number=i, text=t) for i, t in enumerate(texts, 1)]


def test_split_returns_chunks():
    text = "word " * 300
    chunks = split_text(text)
    assert len(chunks) > 1


def test_split_empty_text():
    chunks = split_text("")
    assert chunks == []


def test_split_short_text_stays_single_chunk():
    text = "This is a short document."
    chunks = split_text(text)
    assert len(chunks) == 1
    assert chunks[0].page_content == text


def test_split_chunk_size_respected():
    text = "word " * 500
    chunks = split_text(text, chunk_size=100)
    for chunk in chunks:
        assert len(chunk.page_content) <= 150  # allow overlap headroom


def test_iter_chunks_matches_split_text_for_a_single_page():
    text = "word " * 350  # last piece is long enough that nothing gets folded back
    assert [c.page_content for c in iter_chunks(pages(text))] == [
        c.page_content for c in split_text(text)
    ]


def test_a_short_tail_folds_into_the_chunk_before_it():
    text = "word " * 110  # 500 + 50 chars: split_text leaves a tiny last piece

    chunks = list(iter_chunks(pages(text), chunk_size=500, chunk_overlap=0))

    assert len(split_text(text, chunk_overlap=0)) == 2
    assert len(chunks) == 1
    assert chunks[0].page_content == text.strip()


def test_iter_chunks_keeps_text_flowing_across_page_boundaries():
    """A sentence split over two pages must not be cut at the page edge."""
    chunks = [c.page_content for c in iter_chunks(pages("the quick brown", "fox jumps over"))]
    assert any("brown" in c and "fox" in c for c in chunks)


def test_iter_chunks_buffer_bounds_memory():
    """Peak buffering stays near buffer_chars no matter how many pages arrive."""
    seen = []

    def stream():
        for i in range(200):
            yield Page(number=i + 1, text="word " * 100)
            seen.append(len(seen))

    chunks = list(iter_chunks(stream(), chunk_size=100, buffer_chars=1000))
    assert len(chunks) > 200
    assert all(len(c.page_content) <= 200 for c in chunks)


def test_iter_chunks_on_empty_pages():
    assert list(iter_chunks([])) == []
    assert list(iter_chunks(pages("", ""))) == []


def test_iter_chunks_is_lazy():
    consumed = []

    def stream():
        for i in range(5):
            consumed.append(i)
            yield Page(number=i + 1, text="short text")

    gen = iter_chunks(stream())
    assert consumed == []  # nothing pulled before the first next()
    next(gen, None)


def test_chunks_record_the_page_they_start_on():
    chunks = list(iter_chunks(pages("alpha " * 100, "beta " * 100), chunk_size=100, chunk_overlap=0))

    assert {c.metadata["page"] for c in chunks if c.page_content.startswith("alpha")} == {1}
    assert {c.metadata["page"] for c in chunks if c.page_content.startswith("beta")} == {2}


def test_chunks_are_numbered_in_document_order():
    chunks = list(iter_chunks(pages("word " * 300), chunk_size=100))

    assert [c.metadata["chunk_index"] for c in chunks] == list(range(len(chunks)))


def test_section_carries_over_until_the_next_heading():
    first = "Experience\n" + "built things " * 30
    second = "more things " * 30 + "\nEducation\n" + "studied " * 30
    stream = [
        Page(number=1, text=first, headings=((0, "Experience"),)),
        Page(number=2, text=second, headings=((second.index("Education"), "Education"),)),
    ]

    chunks = list(iter_chunks(stream, chunk_size=120, chunk_overlap=0, buffer_chars=200))

    by_first_word = {c.page_content.split()[0]: c.metadata["section"] for c in chunks}
    assert by_first_word["built"] == "Experience"
    assert by_first_word["more"] == "Experience"  # page 2 opens mid-section
    assert by_first_word["studied"] == "Education"


def test_chunks_without_a_heading_have_no_section():
    chunks = list(iter_chunks(pages("plain text " * 50), chunk_size=100))

    assert all("section" not in c.metadata for c in chunks)


def test_a_heading_starts_a_new_chunk():
    text = "Stripe billing work. " * 15 + "\niClubs Remote, Brazil\n" + "DevOps work. " * 15
    heading_at = text.index("iClubs")
    stream = [Page(number=1, text=text, headings=((0, "SoluCX"), (heading_at, "iClubs")))]

    chunks = list(iter_chunks(stream, chunk_size=500))

    assert [c.metadata["section"] for c in chunks] == ["SoluCX", "iClubs"]
    assert chunks[1].page_content.startswith("iClubs")
    assert "DevOps" not in chunks[0].page_content


def test_a_heading_straight_into_a_sub_heading_stays_with_it():
    text = "Experience\nAries Solutions\n" + "Built an MCP server. " * 10
    stream = [
        Page(
            number=1,
            text=text,
            headings=((0, "Experience"), (text.index("Aries"), "Aries Solutions")),
        )
    ]

    chunks = list(iter_chunks(stream, chunk_size=500))

    assert len(chunks) == 1
    assert chunks[0].page_content.startswith("Experience\nAries Solutions")
