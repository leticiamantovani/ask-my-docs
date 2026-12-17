import re
from dataclasses import dataclass

_APOSTROPHES = str.maketrans({"’": "'", "‘": "'"})


def normalize(text: str) -> str:
    """Lowercase and collapse whitespace so evidence survives PDF extraction.

    pypdf emits double spaces, curly apostrophes and hard line breaks
    mid-sentence; none of that should decide whether a chunk matches.
    """
    return re.sub(r"\s+", " ", text.translate(_APOSTROPHES)).strip().lower()


@dataclass(frozen=True)
class RetrievalScore:
    recall: float  # share of the evidence found anywhere in the chunks
    first_hit: int | None  # 1-based rank of the first chunk holding any evidence


def score_retrieval(chunks: list[str], evidence: list[str]) -> RetrievalScore:
    """Score retrieved chunks against the snippets the answer depends on.

    A snippet only counts when it sits whole inside one chunk, so keep golden
    set evidence short: a long one can straddle a chunk boundary and never
    match even though the fact was retrieved.
    """
    needles = [normalize(e) for e in evidence]
    haystacks = [normalize(c) for c in chunks]

    found = sum(any(n in h for h in haystacks) for n in needles)
    first_hit = next(
        (rank for rank, h in enumerate(haystacks, 1) if any(n in h for n in needles)),
        None,
    )
    return RetrievalScore(recall=found / len(needles), first_hit=first_hit)
