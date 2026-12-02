from dataclasses import dataclass

from openai import OpenAI
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Chunk, Document

client = OpenAI(base_url=settings.embedding_base_url, api_key="ollama")

@dataclass
class RetrievedChunk:
    chunk_id: int
    path: str
    title: str
    heading: str
    text: str
    similarity: float

def embed_query(question: str) -> list[float]:
    resp = client.embeddings.create(model=settings.embedding_model, input=[question])
    return resp.data[0].embedding

def retrieve(db: Session, question: str, k: int = 5) -> list[RetrievedChunk]:
    if not question.strip():
        raise ValueError("question must not be empty")

    query_embedding = embed_query(question=question)
    distance = Chunk.embedding.cosine_distance(query_embedding)
    rows = (
        db.query(Chunk.id, Document.path, Document.title, Chunk.heading, Chunk.text, distance.label("distance"))
        .join(Document, Chunk.document_id == Document.id)
        .filter(Chunk.embedding.isnot(None))
        .filter(Chunk.embedding_model == settings.embedding_model)
        .order_by(distance)
        .limit(k)
        .all()
    )
    return [
        RetrievedChunk(chunk_id=cid, path=path, title=title, heading=heading, text=text, similarity=1-dist)
        for cid, path, title, heading, text, dist in rows
    ]