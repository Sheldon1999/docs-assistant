import json
import time
from pathlib import Path

from app.config import settings
from app.database import SessionLocal
from app.retrieval import retrieve

QUESTIONS_PATH = Path(__file__).resolve().parent.parent / "eval" / "questions.json"
MODES = ["vector", "keyword", "hybrid", "hybrid_rerank"]


def evaluate(mode: str, k: int = 5):
    settings.retrieval_mode = mode
    questions = json.loads(QUESTIONS_PATH.read_text())
    db = SessionLocal()
    rows = []
    try:
        retrieve(db, "warmup", k=1)
        for q in questions:
            t0 = time.perf_counter()
            retrieval = retrieve(db, q["question"], k=k)
            elapsed = time.perf_counter() - t0
            paths = [r.path for r in retrieval.chunks]
            rows.append({
                "question": q["question"],
                "kind": q["kind"],
                "expected": q["paths"],
                "got": paths[0] if paths else None,
                "h1": bool(paths) and paths[0] in q["paths"],
                "h5": any(p in q["paths"] for p in paths),
                "elapsed": elapsed,
            })
    finally:
        db.close()
    return rows


def summarize(rows, kind):
    subset = [r for r in rows if r["kind"] == kind]
    n = len(subset)
    if n == 0:
        return 0, 0, 0
    return sum(r["h1"] for r in subset), sum(r["h5"] for r in subset), n


def main():
    results = {mode: evaluate(mode) for mode in MODES}

    print("| Mode | meaning hit@1 / hit@5 | exact hit@1 / hit@5 | ms/query |")
    print("|---|---|---|---|")
    for mode in MODES:
        rows = results[mode]
        m1, m5, mn = summarize(rows, "meaning")
        e1, e5, en = summarize(rows, "exact")
        avg_ms = sum(r["elapsed"] for r in rows) / len(rows) * 1000
        print(f"| {mode} | {m1}/{mn} / {m5}/{mn} | {e1}/{en} / {e5}/{en} | {avg_ms:.0f} |")

    print("\n--- regressions vs. vector (hit@5 was true under vector, false here) ---")
    baseline = results["vector"]
    for mode in MODES[1:]:
        for base_row, row in zip(baseline, results[mode]):
            if base_row["h5"] and not row["h5"]:
                print(f"{mode}: {row['question']!r} — got {row['got']}, expected one of {row['expected']}")

    print("\n--- full detail per mode ---")
    for mode in MODES:
        print(f"\n{mode}:")
        for r in results[mode]:
            mark = f"{'✓' if r['h1'] else '✗'}/{'✓' if r['h5'] else '✗'}"
            print(f"  [{mark}] ({r['kind']}) {r['question']!r} -> expected {r['expected']}, got {r['got']}")


if __name__ == "__main__":
    main()
