import chunk

from langchain.chat_models import init_chat_model
from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.retrievers import BaseRetriever
from openai import base_url, api_key
from openai.types.shared import reasoning_effort
from pydantic import ConfigDict, Field
from sklearn.metrics import top_k_accuracy_score
from sqlalchemy.orm import Session

from app.answer import SYSTEM_PROMPT, Citation, _bound_response_model, doc_url
from app.ask_service import AskResponse, AskResult
from app.config import settings
from app.llm_errors import upstream_errors
from app.retrieval import RetrievedChunk, retrieve

class DocsRetriever(BaseRetriever):
    db: Session
    top_similarity: float = 0.0
    last_chunks: list[RetrievedChunk] = Field(default_factory=list)
    model_config = ConfigDict(arbitrary_types_allowed=True)

    def _get_relevant_documents(
        self, query: str, *, run_manager: CallbackManagerForRetrieverRun
    ) -> list[Document]:
        result = retrieve(self.db, query)
        self.top_similarity = result.top_similarity
        self.last_chunks = result.chunks
        return [
            Document(
                page_content=chunk.text,
                metadata={
                    "chunk_id": chunk.chunk_id,
                    "path": chunk.path,
                    "title": chunk.title,
                    "heading": chunk.heading,
                }
            )
            for chunk in result.chunks
        ]

PROMPT = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PROMPT),
    ("human", "Question: {question}\n\nPassages:\n{passages}")
])

def _format_docs(docs: list[Document]) -> str:
    return "\n\n".join(
        f"[{i}] {d.metadata['title']} > {d.metadata['heading']}\n{d.page_content}"
        for i, d in enumerate(docs, start=1)
    )

def _llm():
    return init_chat_model(
        settings.llm_model,
        model_provider="openai",
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        timeout=settings.llm_timeout,
        max_tokens=800,
        reasoning_effort="low",
    )

def ask_question(db: Session, question: str) -> AskResult:
    retriever = DocsRetriever(db=db)
    with upstream_errors():
        docs = retriever.invoke(question)
    top_score = retriever.top_similarity
    chunks = retriever.last_chunks

    if not docs or top_score < settings.search_threshold:
        response = AskResponse(found=False, answer=None, citations=[], top_score=top_score)
        return AskResult(response=response, passages=chunks)

    schema = _bound_response_model(len(chunks))
    chain = PROMPT | _llm().with_structured_output(schema)
    with upstream_errors():
        result = chain.invoke({"question": question, "passages": _format_docs(docs)})

    if not result.answerable:
        response = AskResponse(found=False, answer=None, citations=[], top_score=top_score)
        return AskResult(response=response, passages=chunks)

    citations = [
        Citation(
            chunk_id=chunks[i-1].chunk_id, path=chunks[i-1].path,
            title=chunks[i-1].title, heading=chunks[i-1].heading,
            url=doc_url(chunks[i-1].path),
        )
        for i in sorted(set(result.sources))
    ]
    response = AskResponse(found=True, answer=result.ans, citations=citations, top_score=top_score)
    return AskResult(response=response, passages=chunks)





















































