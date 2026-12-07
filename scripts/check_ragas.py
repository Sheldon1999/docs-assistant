"""Compare two ragas scoring runs; exit 1 if any metric regressed beyond noise.

    python -m scripts.check_ragas run1 v2

Only questions scored "status": "scored" in BOTH runs are compared — a
question skipped (declined) or errored in either run has nothing to
compare it against and is excluded, not treated as a 0.
"""
import argparse
import json
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent.parent / "eval"
METRICS = ("faithfulness", "answer_relevancy", "context_precision")

# Measured noise floor (re-scoring the same answers.json twice, same prompt)
# was 0.003. 0.02 is roughly a 6x safety margin above that before a drop
# counts as a real regression rather than judge/measurement noise.
REGRESSION_THRESHOLD = 0.02


def load(run: str) -> dict[str, dict]:
    rows = json.loads((EVAL_DIR / f"ragas_{run}.json").read_text())
    return {r["question"]: r for r in rows}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline")
    parser.add_argument("new")
    args = parser.parse_args()

    baseline = load(args.baseline)
    new = load(args.new)

    compared = [
        q for q in baseline
        if q in new and baseline[q]["status"] == "scored" and new[q]["status"] == "scored"
    ]
    print(f"compared {len(compared)} questions (scored in both {args.baseline!r} and {args.new!r})")

    # The metrics only cover answered questions, so a change that makes the
    # assistant decline its weakest answers raises every mean. Coverage is
    # gated separately: fewer answered questions overall is a regression.
    # ("error" = the assistant answered, the judge failed: still answered.)
    def answered(run: dict[str, dict]) -> set[str]:
        return {q for q, r in run.items() if r["status"] != "skipped"}

    newly_declined = sorted(answered(baseline) - answered(new))
    newly_answered = sorted(answered(new) - answered(baseline))
    for q in newly_declined:
        print(f"  newly declined: {q!r}")
    for q in newly_answered:
        print(f"  newly answered: {q!r}")
    regressed = len(answered(new)) < len(answered(baseline))
    print(f"  answered           {len(answered(baseline))} -> {len(answered(new))}"
          f"{'  <-- REGRESSION' if regressed else ''}")

    for metric in METRICS:
        pairs = [
            (baseline[q][metric], new[q][metric])
            for q in compared
            if baseline[q].get(metric) is not None and new[q].get(metric) is not None
        ]
        if not pairs:
            print(f"  {metric:18} no comparable values")
            continue
        base_mean = sum(b for b, _ in pairs) / len(pairs)
        new_mean = sum(n for _, n in pairs) / len(pairs)
        delta = new_mean - base_mean
        flag = "  <-- REGRESSION" if delta < -REGRESSION_THRESHOLD else ""
        print(f"  {metric:18} {base_mean:.3f} -> {new_mean:.3f} ({delta:+.3f}){flag}")
        if delta < -REGRESSION_THRESHOLD:
            regressed = True

    if regressed:
        print("\nFAIL: fewer questions answered, or a metric dropped by more than 0.02.")
        return 1
    print("\nOK: no metric regressed beyond the noise margin.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())