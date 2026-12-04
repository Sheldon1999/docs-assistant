import json
from pathlib import Path

from app.database import SessionLocal
from app.retrieval import retrieve

QUESTIONS_PATH = Path(__file__).resolve().parent.parent / "eval" / "questions.json"
OFFTOPIC_PATH = Path(__file__).resolve().parent.parent / "eval" / "offtopic.json"


def top1_scores(db, items, group):
    rows = []
    for item in items:
        # The gate compares the best *vector* similarity, whatever RETRIEVAL_MODE is.
        score = retrieve(db, item["question"], k=1).top_similarity
        rows.append({
            "question": item["question"],
            "group": group,
            "note": item.get("difficulty", ""),
            "score": score,
        })
    return rows


def main():
    real = json.loads(QUESTIONS_PATH.read_text())
    offtopic = json.loads(OFFTOPIC_PATH.read_text())

    db = SessionLocal()
    try:
        rows = top1_scores(db, real, "real") + top1_scores(db, offtopic, "offtopic")
    finally:
        db.close()

    rows.sort(key=lambda r: r["score"])

    print("| Score | Group | Question |")
    print("|---|---|---|")
    for r in rows:
        label = r["group"] if not r["note"] else f"{r['group']} ({r['note']})"
        print(f"| {r['score']:.4f} | {label} | {r['question']} |")

    real_scores = [r["score"] for r in rows if r["group"] == "real"]
    offtopic_scores = [r["score"] for r in rows if r["group"] == "offtopic"]
    min_real, max_offtopic = min(real_scores), max(offtopic_scores)

    print()
    print(f"min real score:     {min_real:.4f}")
    print(f"max offtopic score: {max_offtopic:.4f}")

    if min_real > max_offtopic:
        threshold = (min_real + max_offtopic) / 2
        print("\nClean gap between the groups.")
        print(f"Suggested SEARCH_THRESHOLD: {threshold:.4f} (midpoint of the gap)")
    else:
        threshold = max_offtopic + 0.0001
        rejected = [r["question"] for r in rows if r["group"] == "real" and r["score"] <
threshold]
        print("\nOverlap — no threshold cleanly separates both groups.")
        print(f"Suggested SEARCH_THRESHOLD: {threshold:.4f} (just above every off-topic score)")
        print(f"Real questions this would wrongly reject ({len(rejected)}):")
        for q in rejected:
            print(f"  - {q}")


if __name__ == "__main__":
    main()