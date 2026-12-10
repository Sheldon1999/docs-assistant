from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.ask_service import AskResponse, ask_question as ask_question_native
from app.ask_langchain import ask_question as ask_question_langchain
from app.config import settings
from app.auth import require_api_key
from app.database import get_db

router = APIRouter(dependencies=[Depends(require_api_key)])

class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)

    @field_validator("question")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("question must not be blank")
        return v

@router.post("/ask", response_model=AskResponse)
def ask(request: AskRequest, db: Session = Depends(get_db)):
    impl = ask_question_langchain if settings.ask_impl == "langchain" else ask_question_native
    return impl(db, request.question).response
