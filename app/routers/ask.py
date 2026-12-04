from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.answer import Citation, answer_question
from app.config import settings
from app.database import get_db
from app.llm_errors import upstream_errors
from app.retrieval import retrieve
from app.auth import require_api_key

router = APIRouter(dependencies=[Depends(require_api_key)])

class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)

    @field_validator("question")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("question must not be blank")
        return v

class AskResponse(BaseModel):
    found: bool
    answer: str | None
    citations: list[Citation]
    top_score: float

@router.post("/ask", response_model=AskResponse)
def ask(request: AskRequest, db: Session = Depends(get_db)):
    # The search step calls the embedding model too: a model outage there must be a
    # 503 like the chat call, not a 500. Database errors still propagate unchanged.
    with upstream_errors():
        retrieval = retrieve(db, request.question)
    top_score = retrieval.top_similarity

    if not retrieval.chunks or top_score < settings.search_threshold:
        return AskResponse(found=False, answer=None, citations=[], top_score=top_score)

    with upstream_errors():
        result = answer_question(request.question, retrieval.chunks)

    if not result.answerable:
        return AskResponse(found=False, answer=None, citations=[], top_score=top_score)

    return AskResponse(found=True, answer=result.answer, citations=result.citations, top_score=top_score)
