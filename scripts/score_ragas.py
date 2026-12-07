"""Score saved /ask outputs with Ragas, using the local model as the judge.

    python -m scripts.score_ragas run1                      # eval/answers.json -> eval/ragas_run1.json
    python -m scripts.score_ragas breakit --answers eval/breakit_answers.json

Results are written after every question, so a crash or a stopped judge keeps
what was already scored.
"""
import argparse
import asyncio
import json
import math
from pathlib import Path

import httpx
import openai
from openai import AsyncOpenAI
from ragas.embeddings import embedding_factory
from ragas.llms import llm_factory
from ragas.metrics.collections import AnswerRelevancy, ContextPrecision, Faithfulness

from app.config import settings

EVAL_DIR = Path(__file__).resolve().parent.parent / "eval"
QUESTIONS_PATH = EVAL_DIR / "questions.json"
METRICS = ("faithfulness", "answer_relevancy", "context_precision")


class ExplainedFaithfulness(Faithfulness):
    """Keeps the judge's per-statement verdicts; ascore() returns only the number.

    Overrides a private Ragas method: re-check after upgrading ragas (pinned 0.4.4).
    """

    last_verdicts: list[dict] = []

    async def _create_verdicts(self, statements, context):
        verdicts = await super()._create_verdicts(statements, context)
        self.last_verdicts = [
            {"statement": s.statement, "supported": bool(s.verdict), "reason": s.reason}
            for s in verdicts.statements
        ]
        return verdicts


def _number(value: float) -> float | None:
    # Ragas returns NaN when it extracts no statements; NaN isn't valid JSON.
    return None if math.isnan(value) else value


def _judge_unreachable(exc: BaseException) -> bool:
    # Instructor wraps the client error; walk the chain to find the cause.
    while exc is not None:
        if isinstance(exc, (openai.APIConnectionError, httpx.ConnectError)):
            return True
        exc = exc.__cause__ or exc.__context__
    return False


def summarize(results: list[dict]) -> None:
    scored = [r for r in results if r["status"] == "scored"]
    counts = {s: sum(r["status"] == s for r in results) for s in ("scored", "skipped", "error")}
    print(f"\nscored: {counts['scored']}  skipped (declined): {counts['skipped']}  errors: {counts['error']}")
    for m in METRICS:
        values = [r[m] for r in scored if r[m] is not None]
        if values:
            print(f"  {m:18} mean {sum(values) / len(values):.3f}  (n={len(values)})")


def warmup_ollama_context(num_ctx: int = 16384) -> None:
    # Ollama's own context window (prompt+completion) is separate from the
    # OpenAI-style max_tokens we pass through llm_factory, and llm_factory's
    # extra_body kwarg doesn't reach Ollama's native options. The only way
    # found to actually raise it is one native /api/chat call before anything
    # else touches this model; the larger window then stays loaded for every
    # subsequent call through llm_factory too. Verified: without this, a
    # faithfulness check on a long answer hits "finish_reason=length" at
    # exactly 4096 total tokens, no matter how high max_tokens is set.
    base = settings.llm_base_url.removesuffix("/v1")
    httpx.post(
        f"{base}/api/chat",
        json={"model": settings.llm_model, "messages": [{"role": "user", "content": "hi"}],
              "options": {"num_ctx": num_ctx}, "stream": False},
        timeout=120,
    )


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("run", help="run name; output goes to eval/ragas_<run>.json")
    parser.add_argument("--answers", type=Path, default=EVAL_DIR / "answers.json")
    args = parser.parse_args()
    output_path = EVAL_DIR / f"ragas_{args.run}.json"

    warmup_ollama_context()
    llm_client = AsyncOpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key)
    llm = llm_factory(settings.llm_model, client=llm_client, max_tokens=4000, reasoning_effort="low")
    emb_client = AsyncOpenAI(base_url=settings.embedding_base_url, api_key="ollama")
    emb = embedding_factory("openai", model=settings.embedding_model, client=emb_client)

    faithfulness = ExplainedFaithfulness(llm=llm)
    answer_relevancy = AnswerRelevancy(llm=llm, embeddings=emb)
    context_precision = ContextPrecision(llm=llm)

    answers = json.loads(args.answers.read_text())
    references = {q["question"]: q["reference"] for q in json.loads(QUESTIONS_PATH.read_text())}

    results: list[dict] = []
    for a in answers:
        question = a["question"]
        if not a["found"]:
            # Nothing to judge: a declined question is not a 0.
            print(f"skipped (declined): {question!r}")
            results.append({"question": question, "status": "skipped"})
            output_path.write_text(json.dumps(results, indent=2))
            continue

        try:
            faithfulness.last_verdicts = []  # stays empty if Ragas extracts no statements
            f = await faithfulness.ascore(user_input=question, response=a["answer"], retrieved_contexts=a["passages"])
            verdicts = faithfulness.last_verdicts
            r = await answer_relevancy.ascore(user_input=question, response=a["answer"])
            p = await context_precision.ascore(
                user_input=question, reference=references[question], retrieved_contexts=a["passages"],
            )
        except Exception as e:
            if _judge_unreachable(e):
                output_path.write_text(json.dumps(results, indent=2))
                print(f"\nERROR: judge unreachable at {settings.llm_base_url} ({type(e).__name__}).")
                print(f"Stopped at {question!r}; {len(results)} results so far saved to {output_path}.")
                return 1
            print(f"error: {question!r}: {type(e).__name__}: {e}")
            results.append({"question": question, "status": "error", "error": f"{type(e).__name__}: {e}"})
            output_path.write_text(json.dumps(results, indent=2))
            continue

        row = {
            "question": question,
            "status": "scored",
            "faithfulness": _number(f.value),
            "answer_relevancy": _number(r.value),
            "context_precision": _number(p.value),
            "faithfulness_verdicts": verdicts,
        }
        results.append(row)
        output_path.write_text(json.dumps(results, indent=2))
        shown = "  ".join(f"{m}={row[m]:.2f}" if row[m] is not None else f"{m}=n/a" for m in METRICS)
        print(f"{shown}  {question[:60]!r}")

    summarize(results)
    print(f"wrote {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
