from pgvector.sqlalchemy import Vector
from sqlalchemy import Column, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.sql.expression import text
from sqlalchemy.sql.sqltypes import TIMESTAMP
from sqlalchemy.orm import relationship
from .database import Base

class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, nullable=False)
    path = Column(String, unique=True, nullable=False)
    title = Column(String, nullable=False)
    content_sha256 = Column(String(64), nullable=False)
    ingested_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'))

class Chunk(Base):
    __tablename__ = "chunks"
    __tableargs__ = (
        UniqueConstraint("document_id", "position", name="uq_chunks_document_position"),
    )

    id = Column(Integer, primary_key=True, nullable=False)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    position = Column(Integer, nullable=False)
    heading = Column(String, nullable=False)
    text = Column(Text, nullable=False)
    char_count = Column(Integer, nullable=False)
    embedding = Column(Vector(768), nullable=False)
    embedding_model = Column(String, nullable=False)
    document = relationship("Document")