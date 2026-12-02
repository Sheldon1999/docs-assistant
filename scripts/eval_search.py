import json
from pathlib import Path

from app.database import SessionLocal
from app.retrieval import retrieve

QUESTIONS_PATH = Path(__file__).resolve().parent.parent / "eval" / "questions.json"


def evaluate(k: int = 5):
    questions = json.loads(QUESTIONS_PATH.read_text())
    hit_1 = hit_5 = 0
    rows = []
    db = SessionLocal()
    try:
        for q in questions:
            results = retrieve(db, q["question"], k=k)
            paths = [r.path for r in results]
            h1 = bool(paths) and paths[0] == q["path"]
            h5 = q["path"] in paths
            hit_1 += h1
            hit_5 += h5
            rows.append((q["question"], q["path"], paths[0] if paths else None, h1, h5))
    finally:
        db.close()
    return rows, hit_1, hit_5, len(questions)


def main():
    rows, hit_1, hit_5, n = evaluate()
    for question, expected, got, h1, h5 in rows:
        print(f"[{'✓' if h1 else '✗'}/{'✓' if h5 else '✗'}] {question!r} -> expected {expected}, got {got}")
    print(f"\nhit@1: {hit_1}/{n} ({hit_1 / n:.0%})")
    print(f"hit@5: {hit_5}/{n} ({hit_5 / n:.0%})")


if __name__ == "__main__":
    main()