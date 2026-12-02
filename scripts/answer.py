import sys

from app.answer import answer_question
from app.database import SessionLocal
from app.retrieval import retrieve


def main():
    if len(sys.argv) != 2:
        print('usage: python -m scripts.answer "your question"')
        raise SystemExit(1)
    db = SessionLocal()
    try:
        chunks = retrieve(db, sys.argv[1])
    finally:
        db.close()

    result = answer_question(sys.argv[1], chunks)
    print(f"answerable: {result.answerable}")
    print(f"answer: {result.answer}")
    for c in result.citations:
        print(f"  [{c.chunk_id}] {c.path} | {c.title} > {c.heading}")


if __name__ == "__main__":
    main()