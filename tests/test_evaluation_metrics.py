from app.evaluation.metrics import score_retrieval


def test_evidence_matches_across_pdf_line_breaks_and_case():
    chunks = ["Cut deployment\ntime by  40% by redesigning CI/CD"]

    assert score_retrieval(chunks, ["deployment time by 40%"]).recall == 1.0


def test_curly_apostrophes_match_straight_ones():
    chunks = ["Bachelor’s degree, Computer Science"]

    assert score_retrieval(chunks, ["Bachelor's degree"]).recall == 1.0


def test_recall_counts_evidence_spread_over_several_chunks():
    chunks = ["worked at SoluCX", "unrelated", "then iClubs"]

    score = score_retrieval(chunks, ["SoluCX", "iClubs", "iFood"])

    assert score.recall == 2 / 3


def test_first_hit_is_rank_of_first_chunk_with_any_evidence():
    chunks = ["nothing here", "also nothing", "100,000 events per day"]

    assert score_retrieval(chunks, ["100,000"]).first_hit == 3


def test_missing_evidence_scores_zero_with_no_hit():
    score = score_retrieval(["nothing here"], ["100,000"])

    assert score.recall == 0.0
    assert score.first_hit is None


def test_evidence_split_across_chunks_does_not_count():
    """Documents the limitation: a snippet must sit whole inside one chunk."""
    chunks = ["deployment time", "by 40%"]

    assert score_retrieval(chunks, ["deployment time by 40%"]).recall == 0.0
