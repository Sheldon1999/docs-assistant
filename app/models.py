from pgvector.sqlalchemy import Vector
from sqlalchemy import Column, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Computed
from sqlalchemy.sql.expression import text
from sqlalchemy.sql.sqltypes import TIMESTAMP
from sqlalchemy.orm import relationship
from .database import Base
from sqlalchemy.dialects.postgresql import TSVECTOR

class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, nullable=False)
    path = Column(String, unique=True, nullable=False)
    title = Column(String, nullable=False)
    content_sha256 = Column(String(64), nullable=False)
    ingested_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'))

class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "position", name="uq_chunks_document_position"),
        # Declared here so autogenerate knows it exists — otherwise it "fixes" the drift
        # by dropping it, and every search silently falls back to a full scan.
        Index(
            "ix_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        Index("ix_chunks_search_vector_gin", "search_vector", postgresql_using="gin")
    )

    id = Column(Integer, primary_key=True, nullable=False)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    position = Column(Integer, nullable=False)
    heading = Column(String, nullable=False)
    text = Column(Text, nullable=False)
    search_vector = Column(TSVECTOR, Computed("to_tsvector('english', text)", persisted=True))
    char_count = Column(Integer, nullable=False)
    embedding = Column(Vector(768), nullable=True)
    embedding_model = Column(String, nullable=True)
    document = relationship("Document")