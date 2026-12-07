import hashlib
import time
from dataclasses import dataclass
from datetime import datetime, timezone

from openai import OpenAI
from sqlalchemy import Connection, text

from app.chunking import PIPELINE_VERSION, chunk, clean, extract_title
from app.config import EXCLUDED_DOCS, settings
from app.database import SessionLocal, engine
from app.models import Chunk, Document

BATCH_SIZE = 32

client = OpenAI(base_url=settings.embedding_base_url, api_key="ollama")

# One sync at a time across ALL entry points (API, CLI, n8n): two concurrent runs
# would delete and re-insert the same documents' chunks under each other.
REINDEX_LOCK_ID = 727001


def try_acquire_reindex_lock() -> Connection | None:
    """A connection holding the session-level advisory lock, or None if another run has it.
    The lock belongs to this connection: release it with the same one."""
    conn = engine.connect()
    if conn.execute(text("SELECT pg_try_advisory_lock(:id)"), {"id": REINDEX_LOCK_ID}).scalar():
        return conn
    conn.close()
    return None


def release_reindex_lock(conn: Connection) -> None:
    try:
        conn.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": REINDEX_LOCK_ID})
    finally:
        conn.close()

@dataclass
class SyncStats:
    seen: int
    changed: int
    skipped: int
    removed: int
    chunks_embedded: int
    elapsed: float

def embed_texts(texts: list[str]) -> list[list[float]]:
    embeddings = []
    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i:i + BATCH_SIZE]
        resp = client.embeddings.create(model=settings.embedding_model, input=batch)
        embeddings.extend(d.embedding for d in resp.data)
    return embeddings


def is_up_to_date(db, document: Document, content_sha256: str) -> bool:
    if document.content_sha256 != content_sha256:
        return False
    row = db.query(Chunk.embedding_model).filter(Chunk.document_id == document.id).first()
    return row is not None and row[0] == settings.embedding_model


def ingest_document(db, document, rel, title, content_sha256, chunks) -> int:
    if document is None:
        document = Document(path=rel, title=title, content_sha256=content_sha256)
        db.add(document)
        db.flush()  # assigns document.id before chunks reference it
    else:
        db.query(Chunk).filter(Chunk.document_id == document.id).delete()
        document.title = title
        document.content_sha256 = content_sha256
        document.ingested_at = datetime.now(timezone.utc)

    texts = [text for _, text in chunks]
    embeddings = embed_texts(texts) if texts else []
    for position, ((heading, text), embedding) in enumerate(zip(chunks, embeddings)):
        db.add(Chunk(
            document_id=document.id,
            position=position,
            heading=heading,
            text=text,
            char_count=len(text),
            embedding=embedding,
            embedding_model=settings.embedding_model,
        ))
    db.commit()
    return len(chunks)


# Deleting more than this share of the index in one run almost always means the corpus
# path is wrong or a fetch failed, not that the docs really shrank.
MAX_REMOVE_FRACTION = 0.2


def sync_corpus(allow_mass_delete: bool = False) -> SyncStats:
    started = time.perf_counter()
    seen = changed = skipped = chunks_embedded = removed = 0
    seen_paths = []
    db = SessionLocal()
    try:
        for path in sorted(settings.docs_dir.rglob("*.md")):
            rel = path.relative_to(settings.docs_dir).as_posix()
            if rel in EXCLUDED_DOCS:
                continue
            seen += 1
            seen_paths.append(rel)

            cleaned = clean(path.read_text(), path)
            fingerprint = f"pipeline-v{PIPELINE_VERSION}\n{cleaned}"
            content_sha256 = hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()
            document = db.query(Document).filter(Document.path == rel).first()

            if document is not None and is_up_to_date(db, document, content_sha256):
                skipped += 1
                continue

            changed += 1
            title = extract_title(cleaned, rel)
            chunks = chunk(cleaned, title)
            chunks_embedded += ingest_document(db, document, rel, title, content_sha256, chunks)
        stale = db.query(Document).filter(~Document.path.in_(seen_paths))
        to_remove, total = stale.count(), db.query(Document).count()
        if to_remove and seen == 0:
            raise RuntimeError(f"found 0 documents in {settings.docs_dir}: refusing to delete all {total} indexed documents")
        if to_remove > max(5, MAX_REMOVE_FRACTION * total) and not allow_mass_delete:
            raise RuntimeError(
                f"would remove {to_remove}/{total} documents: refusing (pass --allow-mass-delete if intended)"
            )
        removed = stale.delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()

    return SyncStats(
        seen=seen, changed=changed, skipped=skipped, removed=removed,
        chunks_embedded=chunks_embedded, elapsed=time.perf_counter() - started,
    )