import argparse
import json
from pathlib import Path

from app.ask_service import ask_question as ask_question_native
from app.ask_langchain import ask_question as ask_question_langchain
from app.config import settings
from app.database import SessionLocal
from app.retrieval import RetrievedChunk

QUESTION_PATH = Path(__file__).resolve().parent.parent / "eval" / "questions.json"
OUTPUT_PATH = Path(__file__).resolve().parent.parent / "eval" / "answers.json"

def format_passage(chunk: RetrievedChunk) -> str:
    return f'From the FastAPI documentation page "{chunk.title}" > {chunk.heading}:\n{chunk.text}'

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args()

    questions = json.loads(QUESTION_PATH.read_text())
    db = SessionLocal()
    entries = []
    try:
        for q in questions:
            impl = ask_question_langchain if settings.ask_impl == "langchain" else ask_question_native
            result = impl(db, q["question"])
            entries.append({
                "question": q["question"],
                "found": result.response.found,
                "answer": result.response.answer,
                "passages": [format_passage(c) for c in result.passages],
            })
            mark = "✓" if result.response.found else "x"
            print(f"{mark} {q['question']!r} ({len(result.passages)} passages)")
    finally:
        db.close()

    args.out.write_text(json.dumps(entries, indent=2))
    print(f"\nwrote {len(entries)} entries to {args.out}")

if __name__ == "__main__":
    main()