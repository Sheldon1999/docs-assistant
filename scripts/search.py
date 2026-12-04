import sys

from app.database import SessionLocal
from app.retrieval import retrieve


def main():
    if len(sys.argv) != 2:
        print('usage: python -m scripts.search "your question"')
        raise SystemExit(1)
    db = SessionLocal()
    try:
        retrieval = retrieve(db, sys.argv[1])
    except ValueError as e:
        raise SystemExit(f"error: {e}")
    finally:
        db.close()
    for r in retrieval.chunks:
        print(f"{r.similarity:.4f}  {r.path}  | {r.heading}")


if __name__ == "__main__":
    main()
