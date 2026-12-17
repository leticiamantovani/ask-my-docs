"""Evaluate the RAG pipeline as a LangSmith experiment.

golden_set.json is the source of truth: it lives in git next to the code and is
synced to a LangSmith dataset before every run, so an edit becomes a new dataset
version and each experiment records which version it was scored against.

Each source PDF is ingested into a throwaway collection with the same loader,
splitter and indexer the upload endpoint uses, so a change to ingestion shows
up in the scores, not only changes to retrieval or the prompt.

    python -m app.evaluation.run                   # retrieval + answer grading
    python -m app.evaluation.run --retrieval-only  # no chat model calls
    python -m app.evaluation.run --prefix chunk-1000 --description "..."
    python -m app.evaluation.run --local-prompt    # app/rag/prompts.py, not the Hub
    python -m app.evaluation.run --repetitions 3   # average out sampling noise
"""
import argparse
import asyncio
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean
from typing import Literal
from uuid import uuid4

from langchain.chat_models import init_chat_model
from langsmith import Client, aevaluate
from langsmith.schemas import Example, ExampleCreate, ExampleUpdate
from pydantic import BaseModel

from app.core.config import settings
from app.db.vector_store import get_vector_store
from app.evaluation.metrics import score_retrieval
from app.ingestion.indexer import index_chunks
from app.ingestion.loader import iter_pdf_pages
from app.ingestion.splitter import iter_chunks
from app.rag.pipeline import RAGState, get_rag_graph
from app.rag.prompts import RAG_PROMPT_NAME, build_rag_prompt
from app.rag.retriever import TOP_K, retrieve
from app.services.prompt_registry import PromptRegistry

GOLDEN_SET = Path(__file__).with_name("golden_set.json")
DATASET_NAME = "ask-my-docs-golden"
CUTOFFS = sorted({1, 3, 5, TOP_K})
GRADE_SCORES = {"correct": 1.0, "partial": 0.5, "incorrect": 0.0}
# Pinned apart from settings.chat_model: a judge that changes with the model
# under test breaks comparisons between experiments, and a model grading its
# own family's output tends to be lenient.
JUDGE_MODEL = "gemini-3.8-flash"

CORRECTNESS_PROMPT = """\
You are grading a document question-answering system against a reference answer.

Question: {question}
Reference answer: {ground_truth}
System answer: {answer}

Grade the system answer:
- correct: gives every fact the question asks for, and nothing contradicts the \
reference.
- partial: gives only part of what the question asks for, or is too vague to check.
- incorrect: wrong, contradicts the reference, or declines to answer when the \
reference has an answer.

The reference may carry context the question did not ask for (how, where, why); \
leaving that out is fine. If the reference says the information is not in the \
document, declining is correct and any invented answer is incorrect. Extra \
detail beyond the reference is fine as long as it does not contradict it. Give \
a one-sentence reason.\
"""

FAITHFULNESS_PROMPT = """\
You are checking whether an answer is grounded in the context it was given.

<context>
{context}
</context>

Question: {question}
Answer: {answer}

Break the answer into short, self-contained factual claims. Skip greetings, \
the user's name and statements that the information was not found. Mark a claim \
supported only if the context states it or it follows directly from what the \
context states; anything that needs outside knowledge or a guess is unsupported. \
Judge against the context alone, not against what you believe is true.\
"""


class Case(BaseModel):
    question: str
    ground_truth: str
    document: str  # PDF path, relative to the golden set file
    evidence: list[str] = []  # snippets the answer needs; empty = unanswerable

    @property
    def inputs(self) -> dict:
        return {"question": self.question, "document": self.document}

    @property
    def outputs(self) -> dict:
        return {"ground_truth": self.ground_truth, "evidence": self.evidence}


class Verdict(BaseModel):
    grade: Literal["correct", "partial", "incorrect"]
    reason: str


class Claim(BaseModel):
    claim: str
    supported: bool


class Grounding(BaseModel):
    claims: list[Claim]


def load_cases(path: Path) -> list[Case]:
    return [Case.model_validate(raw) for raw in json.loads(path.read_text())]


def sync_dataset(client: Client, cases: list[Case]) -> None:
    """Make the LangSmith dataset match the golden set, keyed by question.

    Only real differences are written, so a run with no edits does not mint a
    new dataset version.
    """
    if not client.has_dataset(dataset_name=DATASET_NAME):
        client.create_dataset(
            DATASET_NAME, description="Synced from app/evaluation/golden_set.json"
        )

    existing: dict[str, Example] = {
        ex.inputs["question"]: ex for ex in client.list_examples(dataset_name=DATASET_NAME)
    }
    wanted = {case.question: case for case in cases}

    stale = [ex.id for question, ex in existing.items() if question not in wanted]
    new = [
        ExampleCreate(inputs=case.inputs, reference_outputs=case.outputs)
        for question, case in wanted.items()
        if question not in existing
    ]
    changed = [
        ExampleUpdate(id=existing[question].id, inputs=case.inputs, outputs=case.outputs)
        for question, case in wanted.items()
        if question in existing
        and (existing[question].inputs, existing[question].outputs) != (case.inputs, case.outputs)
    ]

    if stale:
        client.delete_examples(stale)
    if new:
        client.create_examples(dataset_name=DATASET_NAME, examples=new)
    if changed:
        client.update_examples(dataset_name=DATASET_NAME, updates=changed)
    print(f"dataset {DATASET_NAME}: {len(new)} added, {len(changed)} updated, {len(stale)} removed")


def make_target(collections: dict[str, str], retrieval_only: bool):
    graph = None if retrieval_only else get_rag_graph()

    async def rag(inputs: dict) -> dict:
        collection_name = collections[inputs["document"]]
        if graph is None:
            documents = await retrieve(inputs["question"], collection_name)
            return {"contexts": [doc.page_content for doc in documents]}

        state: RAGState = {
            "question": inputs["question"],
            "collection_name": collection_name,
            "conversation_id": uuid4(),
            "history": [],
            "documents": [],
            "context": "",
            "answer": "",
            "user_id": None,
            "user_name": None,
        }
        final = await graph.ainvoke(state)
        return {
            "answer": final["answer"],
            "contexts": [doc.page_content for doc in final["documents"]],
        }

    return rag


def retrieval(outputs: dict, reference_outputs: dict) -> dict:
    evidence = reference_outputs["evidence"]
    if not evidence:
        return {"results": []}  # unanswerable case: there is nothing to find

    chunks = outputs["contexts"]
    results = [
        {"key": f"recall@{c}", "score": score_retrieval(chunks[:c], evidence).recall}
        for c in CUTOFFS
    ]
    first_hit = score_retrieval(chunks, evidence).first_hit
    # Averaged across the experiment this is MRR.
    results.append({"key": "reciprocal_rank", "score": 1 / first_hit if first_hit else 0.0})
    return {"results": results}


def make_correctness(judge):
    grader = judge.with_structured_output(Verdict)

    async def correctness(inputs: dict, outputs: dict, reference_outputs: dict) -> dict:
        verdict: Verdict = await grader.ainvoke(CORRECTNESS_PROMPT.format(
            question=inputs["question"],
            ground_truth=reference_outputs["ground_truth"],
            answer=outputs["answer"],
        ))
        return {
            "key": "correctness",
            "score": GRADE_SCORES[verdict.grade],
            "comment": f"{verdict.grade}: {verdict.reason}",
        }

    return correctness


def make_faithfulness(judge):
    """Share of the answer's claims the retrieved context backs up.

    Needs no reference answer, only what the pipeline itself saw, so it
    separates "retrieval missed it" from "the model made it up".
    """
    grader = judge.with_structured_output(Grounding)

    async def faithfulness(inputs: dict, outputs: dict) -> dict:
        grounding: Grounding = await grader.ainvoke(FAITHFULNESS_PROMPT.format(
            context="\n\n".join(outputs["contexts"]),
            question=inputs["question"],
            answer=outputs["answer"],
        ))
        if not grounding.claims:
            return {"results": []}  # a refusal asserts nothing to check

        unsupported = [c.claim for c in grounding.claims if not c.supported]
        return {
            "key": "faithfulness",
            "score": 1 - len(unsupported) / len(grounding.claims),
            "comment": (
                "unsupported: " + "; ".join(unsupported)
                if unsupported
                else f"all {len(grounding.claims)} claims supported"
            ),
        }

    return faithfulness


async def run(args: argparse.Namespace) -> None:
    cases = load_cases(args.golden)
    client = Client()
    sync_dataset(client, cases)
    if args.local_prompt:
        PromptRegistry.get().override(RAG_PROMPT_NAME, build_rag_prompt())

    collections = {document: f"eval_{uuid4()}" for document in {c.document for c in cases}}
    try:
        chunk_counts = {}
        for document, collection_name in collections.items():
            with open(args.golden.parent / document, "rb") as stream:
                chunks = iter_chunks(
                    iter_pdf_pages(stream), args.chunk_size, args.chunk_overlap
                )
                chunk_counts[document] = await index_chunks(chunks, collection_name)

        evaluators = [retrieval]
        if not args.retrieval_only:
            judge = init_chat_model(args.judge_model, model_provider="google_genai")
            evaluators += [make_correctness(judge), make_faithfulness(judge)]

        results = await aevaluate(
            make_target(collections, args.retrieval_only),
            data=DATASET_NAME,
            evaluators=evaluators,
            experiment_prefix=args.prefix,
            description=args.description,
            metadata={
                "chat_model": settings.chat_model,
                "embedding_model": settings.embedding_model,
                "judge_model": None if args.retrieval_only else args.judge_model,
                "top_k": TOP_K,
                "chunk_size": args.chunk_size,
                "chunk_overlap": args.chunk_overlap,
                "chunks_per_document": chunk_counts,
                "prompt": "local" if args.local_prompt else "hub",
            },
            num_repetitions=args.repetitions,
            max_concurrency=args.concurrency,
            client=client,
        )
        await _print_summary(results, chunk_counts)
    finally:
        for collection_name in collections.values():
            await asyncio.to_thread(get_vector_store(collection_name).delete_collection)


async def _print_summary(results, chunk_counts: dict[str, int]) -> None:
    """Terminal digest of the experiment; the per-case detail lives in LangSmith."""
    scores: dict[str, list[float]] = defaultdict(list)
    async for row in results:
        for result in row["evaluation_results"]["results"]:
            if result.score is not None:
                scores[result.key].append(result.score)

    print(f"\nchunks per document: {chunk_counts} (top_k={TOP_K})")
    for key, values in scores.items():
        print(f"  {key:<16} {mean(values):.2f}  (n={len(values)})")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--golden", type=Path, default=GOLDEN_SET)
    parser.add_argument("--retrieval-only", action="store_true",
                        help="skip answer generation and grading")
    parser.add_argument("--judge-model", default=JUDGE_MODEL)
    parser.add_argument("--prefix", default="rag", help="experiment name prefix")
    parser.add_argument("--description", help="what changed in this run")
    parser.add_argument("--chunk-size", type=int, default=settings.chunk_size)
    parser.add_argument("--chunk-overlap", type=int, default=settings.chunk_overlap)
    parser.add_argument("--local-prompt", action="store_true",
                        help="use app/rag/prompts.py instead of the published Hub prompt")
    parser.add_argument("--repetitions", type=int, default=1,
                        help="runs per case; >1 averages out the chat model's sampling noise")
    parser.add_argument("--concurrency", type=int, default=2,
                        help="cases evaluated at once; keep low on the free Gemini tier")
    asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    main()
