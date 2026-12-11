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
from langfuse.openai import AsyncOpenAI
from ragas.embeddings import embedding_factory
from ragas.llms import llm_factory
from ragas.metrics.collections import AnswerRelevancy, ContextPrecision, Faithfulness
from langfuse import get_client

from app.config import settings

EVAL_DIR = Path(__file__).resolve().parent.parent / "eval"
QUESTIONS_PATH = EVAL_DIR / "questions.json"
METRICS = ("faithfulness", "answer_relevancy", "context_precision")

# gpt-oss:20b with a 16k context baked in (eval/judge.Modelfile). Ollama's
# default window is 4096 tokens: long answers + 5 passages overflowed it
# ("finish_reason=length" / IncompleteOutputException) whatever max_tokens
# said. A one-off native call with options.num_ctx doesn't stick: the next
# OpenAI-style request (what Ragas sends) reloads the model at 4096 (verified
# with `ollama ps`). A model created with PARAMETER num_ctx keeps 16384.
JUDGE_MODEL = "gpt-oss-20b-judge"
JUDGE_SETUP = "ollama create gpt-oss-20b-judge -f eval/judge.Modelfile"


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


async def check_judge_exists(client: AsyncOpenAI) -> None:
    try:
        await client.models.retrieve(JUDGE_MODEL)
    except openai.NotFoundError:
        raise SystemExit(f"judge model {JUDGE_MODEL!r} not found; create it once with:\n  {JUDGE_SETUP}")


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("run", help="run name; output goes to eval/ragas_<run>.json")
    parser.add_argument("--answers", type=Path, default=EVAL_DIR / "answers.json")
    args = parser.parse_args()
    output_path = EVAL_DIR / f"ragas_{args.run}.json"

    try:
        llm_client = AsyncOpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key)
        await check_judge_exists(llm_client)
        llm = llm_factory(JUDGE_MODEL, client=llm_client, max_tokens=4000, reasoning_effort="low")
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
                print(f"skipped (declined): {question!r}")
                results.append({"question": question, "status": "skipped"})
                output_path.write_text(json.dumps(results, indent=2))
                continue

            try:
                faithfulness.last_verdicts = []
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
    finally:
        get_client().flush()

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
