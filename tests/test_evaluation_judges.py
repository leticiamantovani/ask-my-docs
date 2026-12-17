import pytest

from app.evaluation.run import (
    Claim,
    Grounding,
    Verdict,
    make_correctness,
    make_faithfulness,
)


class FakeJudge:
    """Stands in for the chat model: returns a canned structured reply."""

    def __init__(self, reply):
        self.reply = reply
        self.prompts: list[str] = []

    def with_structured_output(self, schema):
        return self

    async def ainvoke(self, prompt):
        self.prompts.append(prompt)
        return self.reply


INPUTS = {"question": "Where did she work?", "document": "documents/resume.pdf"}
OUTPUTS = {"answer": "At iFood and Google.", "contexts": ["iFood AI Engineer", "SoluCX"]}


@pytest.mark.asyncio
async def test_faithfulness_is_share_of_supported_claims():
    judge = FakeJudge(Grounding(claims=[
        Claim(claim="She worked at iFood", supported=True),
        Claim(claim="She worked at Google", supported=False),
    ]))

    result = await make_faithfulness(judge)(INPUTS, OUTPUTS)

    assert result["key"] == "faithfulness"
    assert result["score"] == 0.5
    assert "She worked at Google" in result["comment"]


@pytest.mark.asyncio
async def test_faithfulness_sees_every_retrieved_chunk():
    judge = FakeJudge(Grounding(claims=[Claim(claim="x", supported=True)]))

    await make_faithfulness(judge)(INPUTS, OUTPUTS)

    assert "iFood AI Engineer" in judge.prompts[0]
    assert "SoluCX" in judge.prompts[0]


@pytest.mark.asyncio
async def test_refusal_with_no_claims_is_not_scored():
    judge = FakeJudge(Grounding(claims=[]))

    result = await make_faithfulness(judge)(INPUTS, OUTPUTS)

    assert result == {"results": []}


@pytest.mark.asyncio
async def test_correctness_maps_grade_to_score():
    judge = FakeJudge(Verdict(grade="partial", reason="missing the period"))

    result = await make_correctness(judge)(
        INPUTS, OUTPUTS, {"ground_truth": "At iFood, 02/2024 - 01/2026.", "evidence": []}
    )

    assert result["score"] == 0.5
    assert result["comment"] == "partial: missing the period"
