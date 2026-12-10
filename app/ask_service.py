from dataclasses import dataclass

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.answer import Citation, answer_question
from app.config import settings
from app.llm_errors import upstream_errors
from app.retrieval import RetrievedChunk, retrieve

class AskResponse(BaseModel):
    found: bool
    answer: str | None
    citations: list[Citation]
    top_score: float

@dataclass
class AskResult:
    response: AskResponse
    passages: list[RetrievedChunk]

def ask_question(db: Session, question: str) -> AskResult:
    with upstream_errors():
        retrieval = retrieve(db, question)
    top_score = retrieval.top_similarity

    if not retrieval.chunks or top_score < settings.search_threshold:
        response = AskResponse(found=False, answer=None, citations=[], top_score=top_score)
        return AskResult(response=response, passages=retrieval.chunks)

    with upstream_errors():
        result = answer_question(question, retrieval.chunks)

    if not result.answerable:
        response = AskResponse(found=False, answer=None, citations=[], top_score=top_score)
        return AskResult(response=response, passages=retrieval.chunks)

    response = AskResponse(found=True, answer=result.answer, citations=result.citations, top_score=top_score)
    return AskResult(response=response, passages=retrieval.chunks)

def selected_ask_question():
    """The /ask implementation chosen by ASK_IMPL. LangChain is imported only
    when selected: imported eagerly by the router, it (plus a stray sklearn
    import) loaded in every process, native mode included."""
    if settings.ask_impl == "langchain":
        from app.ask_langchain import ask_question as langchain_ask_question
        return langchain_ask_question
    return ask_question
