"""The /ask pipeline built with LangChain (ASK_IMPL=langchain), for comparison
with the native one in app/ask_service.py. Same retrieval, prompt, schema and
gates; only the LLM-invocation path differs. Results: eval/results.md."""
import functools
import logging

from fastapi import HTTPException, status
from langchain.chat_models import init_chat_model
from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.exceptions import OutputParserException
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.retrievers import BaseRetriever
from pydantic import ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

from app.answer import SYSTEM_PROMPT, Citation, _bound_response_model, doc_url
from app.ask_service import AskResponse, AskResult
from app.config import settings
from app.llm_errors import upstream_errors
from app.retrieval import RetrievedChunk, retrieve

logger = logging.getLogger(__name__)

# Tracing: no Langfuse CallbackHandler here. Importing langfuse.openai (app.llm,
# app.retrieval) wraps every OpenAI call in the process, LangChain's own client
# included; the handler recorded the same call a second time (ChatOpenAI +
# nested OpenAI-generation, 1,225 tokens each), doubling tokens and cost.

# with_structured_output raises these when the model's output fails the schema
# (e.g. citing passage 9 of 5). Instructor retries those itself, feeding the
# error back to the model; LangChain doesn't — without this, one bad output
# was an unhandled HTTP 500 (verified with a stand-in model).
INVALID_OUTPUT = (ValidationError, OutputParserException)
MAX_ATTEMPTS = 3  # same as Instructor's max_retries=2 in app/answer.py


class DocsRetriever(BaseRetriever):
    db: Session
    top_similarity: float = 0.0
    last_chunks: list[RetrievedChunk] = Field(default_factory=list)
    model_config = ConfigDict(arbitrary_types_allowed=True)

    def _get_relevant_documents(
        self, query: str, *, run_manager: CallbackManagerForRetrieverRun
    ) -> list[Document]:
        result = retrieve(self.db, query)
        # The gate needs the vector similarity; Documents don't carry a score.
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
                },
            )
            for chunk in result.chunks
        ]


# Passages go in as a *value*: their {braces} stay literal text. Concatenated
# into the template string they'd be parsed as variables (KeyError, or a
# passage's "{question}" filled with the user's question) — verified.
PROMPT = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PROMPT),
    ("human", "Question: {question}\n\nPassages:\n{passages}"),
])


def _format_docs(docs: list[Document]) -> str:
    return "\n\n".join(
        f"[{i}] {d.metadata['title']} > {d.metadata['heading']}\n{d.page_content}"
        for i, d in enumerate(docs, start=1)
    )


@functools.lru_cache(maxsize=1)
def _llm():
    # Same settings as the native call (max_tokens=800, reasoning_effort="low").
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
    chain = (PROMPT | _llm().with_structured_output(schema)).with_retry(
        retry_if_exception_type=INVALID_OUTPUT,
        stop_after_attempt=MAX_ATTEMPTS,
        wait_exponential_jitter=False,  # retry immediately, like Instructor
    )
    try:
        with upstream_errors():
            result = chain.invoke({"question": question, "passages": _format_docs(docs)})
    except INVALID_OUTPUT as e:
        logger.warning("LLM output invalid after %d attempts: %s", MAX_ATTEMPTS, e)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail="The model could not produce a valid result"
        ) from e

    if not result.answerable:
        response = AskResponse(found=False, answer=None, citations=[], top_score=top_score)
        return AskResult(response=response, passages=chunks)

    citations = [
        Citation(
            chunk_id=chunks[i - 1].chunk_id, path=chunks[i - 1].path,
            title=chunks[i - 1].title, heading=chunks[i - 1].heading,
            url=doc_url(chunks[i - 1].path),
        )
        for i in sorted(set(result.sources))
    ]
    response = AskResponse(found=True, answer=result.ans, citations=citations, top_score=top_score)
    return AskResult(response=response, passages=chunks)
