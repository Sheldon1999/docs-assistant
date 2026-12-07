import functools

from dataclasses import dataclass

from openai import OpenAI
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Chunk, Document

from sqlalchemy import func

client = OpenAI(base_url=settings.embedding_base_url, api_key="ollama")

@dataclass
class RetrievedChunk:
    chunk_id: int
    path: str
    title: str
    heading: str
    text: str
    similarity: float

@dataclass
class RetrievalResult:
    chunks: list[RetrievedChunk]
    top_similarity: float

def embed_query(question: str) -> list[float]:
    resp = client.embeddings.create(model=settings.embedding_model, input=[question])
    return resp.data[0].embedding

def vector_search(db: Session, question: str, k: int = 5) -> list[RetrievedChunk]:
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

def keyword_search(db: Session, question: str, k: int = 20) -> list[RetrievedChunk]:
    query = func.websearch_to_tsquery("english", question)
    rank = func.ts_rank_cd(Chunk.search_vector, query)
    rows = (
        db.query(Chunk.id, Document.path, Document.title, Chunk.heading, Chunk.text, rank.label("rank"))
        .join(Document, Chunk.document_id == Document.id)
        .filter(Chunk.search_vector.op("@@")(query))
        .filter(Chunk.embedding_model == settings.embedding_model)
        .order_by(rank.desc())
        .limit(k)
        .all()
    )
    return [
        RetrievedChunk(chunk_id=cid, path=path, title=title, text=text, heading=heading, similarity=rank)
        for cid, path, title, heading, text, rank in rows
    ]

RRF_K = 60
CANDIDATE_POOL = 20

def rrf_fuse(*ranked_lists: list[RetrievedChunk], k: int = RRF_K) -> list[RetrievedChunk]:
    """Reciprocal Rank Fusion: merge any number of independently-ranked result
    lists into one, ranked by sum of 1/(k + rank) across the lists a chunk
    appears in. Pure function, no DB access, so it's testable on its own."""
    scores: dict[int, float] = {}
    chunks: dict[int, RetrievedChunk] = {}
    for results in ranked_lists:
        for rank, r in enumerate(results, start=1):
            scores[r.chunk_id] = scores.get(r.chunk_id, 0.0) + 1 / (k + rank)
            chunks[r.chunk_id] = r

    ranked_ids = sorted(scores, key=lambda cid: scores[cid], reverse=True)
    return [
        RetrievedChunk(
            chunk_id=cid, path=chunks[cid].path, title=chunks[cid].title,
            heading=chunks[cid].heading, text=chunks[cid].text, similarity=scores[cid],
        )
        for cid in ranked_ids
    ]

def hybrid_search(db: Session, question: str, k: int = 5, vector_results: list[RetrievedChunk] | None = None) -> list[RetrievedChunk]:
    if vector_results is None:
        vector_results = vector_search(db, question, k=CANDIDATE_POOL)
    keyword_results = keyword_search(db, question, k=CANDIDATE_POOL)
    return rrf_fuse(vector_results, keyword_results, k=RRF_K)[:k]

@functools.lru_cache(maxsize=1)
def _reranker():
    # Imported here, not at module top: sentence-transformers pulls in PyTorch
    # (import: ~2.5 s, +~360 MB RSS per process), which the default vector mode never uses.
    from sentence_transformers import CrossEncoder

    return CrossEncoder("cross-encoder/ms-marco-MiniLM-L6-v2")

def rerank(question: str, candidates: list[RetrievedChunk], top_k: int = 5) -> list[RetrievedChunk]:
    if not candidates:
        return []
    results = _reranker().rank(question, [c.text for c in candidates], top_k=top_k)
    return [candidates[r["corpus_id"]] for r in results]

def retrieve(db: Session, question: str, k: int = 5) -> RetrievalResult:
    k = 1  # TEMP: deliberately breaks retrieval, to verify the CI gate catches it
    vector_results = vector_search(db, question, k=CANDIDATE_POOL)
    top_similarity = vector_results[0].similarity if vector_results else 0.0

    mode = settings.retrieval_mode
    if mode == "vector":
        chunks = vector_results[:k]
    elif mode == "keyword":
        chunks = keyword_search(db, question, k=k)
    elif mode == "hybrid":
        chunks = hybrid_search(db, question, k=k, vector_results=vector_results)
    elif mode == "hybrid_rerank":
        candidates = hybrid_search(db, question, k=CANDIDATE_POOL, vector_results=vector_results)
        chunks = rerank(question, candidates, top_k=k)
    else:
        raise ValueError(f"unknown RETRIEVAL_MODE: {mode!r}")

    return RetrievalResult(chunks=chunks, top_similarity=top_similarity)
