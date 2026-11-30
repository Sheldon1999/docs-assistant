import sys
from dataclasses import dataclass

from openai import OpenAI

from app.config import settings
from app.database import SessionLocal
from app.models import Chunk, Document

client = OpenAI(base_url=settings.embedding_base_url, api_key="ollama")

@dataclass
class SearchResult:
    path: str
    heading: str
    similarity: float


def embed_query(question: str) -> list[float]:
    resp = client.embeddings.create(model=settings.embedding_model, input=[question])
    return resp.data[0].embedding

def search(question: str, k: int = 5) -> list[SearchResult]:
    if not question.strip():
        # An empty string still embeds (Week 7) and scored 0.38 here — higher than an
        # off-topic question. Reject it instead of returning confident-looking noise.
        raise ValueError("question must not be empty")
    query_embedding = embed_query(question)
    db = SessionLocal()
    try:
        distance = Chunk.embedding.cosine_distance(query_embedding)
        rows = (
            db.query(Document.path, Chunk.heading, distance.label("distance"))
            .join(Document, Chunk.document_id == Document.id)
            .filter(Chunk.embedding.isnot(None))
            # Never compare vectors from different models (e.g. a half-finished re-ingest).
            .filter(Chunk.embedding_model == settings.embedding_model)
            .order_by(distance)
            .limit(k)
            .all()
        )
    finally:
        db.close()
    return [SearchResult(path=path, heading=heading, similarity=1 - dist) for path, heading, dist in rows]

def main():
    if len(sys.argv) != 2:
        print('usage: python -m scripts.search "your question"')
        raise SystemExit(1)
    try:
        results = search(sys.argv[1])
    except ValueError as e:
        raise SystemExit(f"error: {e}")
    for r in results:
        print(f"{r.similarity:.4f}  {r.path}  | {r.heading}")


if __name__ == "__main__":
    main()