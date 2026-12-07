import asyncio

from openai import AsyncOpenAI
from ragas.llms import llm_factory
from ragas.metrics.collections import Faithfulness

from app.config import settings
from app.database import SessionLocal
from app.models import Chunk, Document
from scripts.score_ragas import JUDGE_MODEL, check_judge_exists

async def main():
    db = SessionLocal()
    try:
        row = (
            db.query(Document.title, Chunk.heading, Chunk.text)
            .join(Document, Chunk.document_id == Document.id)
            .filter(Document.path == "tutorial/response-status-code.md")
            .filter(Chunk.text.ilike("%default status code%"))
            .first()
        )
    finally:
        db.close()
    title, heading, text = row
    context = f'From the FastAPI documentation, page "{title}" > {heading}:\n{text}'

    client = AsyncOpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key)
    await check_judge_exists(client)
    llm = llm_factory(JUDGE_MODEL, client=client, max_tokens=4000, reasoning_effort="low")
    faithfulness = Faithfulness(llm=llm)

    correct = await faithfulness.ascore(
        user_input="what's the default HTTP status code for a successful response",
        response="The default status code in FastAPI is 200.",
        retrieved_contexts=[context],
    )
    wrong = await faithfulness.ascore(
        user_input="what's the default HTTP status code for a successful response",
        response="The default status code in FastAPI is 201.",
        retrieved_contexts=[context],
    )
    print("correct (200) faithfulness:", correct.value)
    print("wrong   (201) faithfulness:", wrong.value)
    if correct.value <= wrong.value:
        print("\nSTOP: judge can't tell correct from wrong — do not proceed to scoring all 18.")
    else:
        print("\nOK: judge discriminates correctly.")


if __name__ == "__main__":
    asyncio.run(main())