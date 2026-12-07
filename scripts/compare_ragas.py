"""Compare two Ragas runs question by question.

    python -m scripts.compare_ragas run1 run2

Scoring the same saved answers twice gives the judge's noise floor: a later
change whose effect is smaller than these differences is not a measured change.
"""
import json
import sys
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent.parent / "eval"
METRICS = ("faithfulness", "answer_relevancy", "context_precision")


def load(run: str) -> dict[str, dict]:
    rows = json.loads((EVAL_DIR / f"ragas_{run}.json").read_text())
    return {r["question"]: r for r in rows if r["status"] == "scored"}


def mean(values: list[float]) -> float:
    return sum(values) / len(values)


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("usage: python -m scripts.compare_ragas <run_a> <run_b>")
    name_a, name_b = sys.argv[1], sys.argv[2]
    a, b = load(name_a), load(name_b)
    both = [q for q in a if q in b]
    print(f"questions scored in both runs: {len(both)}\n")

    print(f"| Metric | {name_a} mean | {name_b} mean | difference | largest per-question difference |")
    print("|---|---|---|---|---|")
    for m in METRICS:
        pairs = [(q, a[q][m], b[q][m]) for q in both if a[q][m] is not None and b[q][m] is not None]
        if not pairs:
            print(f"| {m} | n/a | n/a | n/a | n/a |")
            continue
        mean_a, mean_b = mean([x for _, x, _ in pairs]), mean([y for _, _, y in pairs])
        q_max, x, y = max(pairs, key=lambda p: abs(p[1] - p[2]))
        print(f"| {m} | {mean_a:.3f} | {mean_b:.3f} | {mean_b - mean_a:+.3f} | {abs(x - y):.2f} ({q_max[:50]!r}: {x:.2f} → {y:.2f}) |")

    print(f"\nlowest faithfulness in {name_a}, with the judge's reasons for unsupported statements:")
    lowest = sorted((q for q in both if a[q]["faithfulness"] is not None), key=lambda q: a[q]["faithfulness"])[:3]
    for q in lowest:
        print(f"\n  {a[q]['faithfulness']:.2f}  {q!r}")
        for v in a[q].get("faithfulness_verdicts", []):
            if not v["supported"]:
                print(f"    - {v['statement']}\n      judge: {v['reason']}")


if __name__ == "__main__":
    main()
