import sys

import psycopg
from openai import OpenAI

from app.config import settings

client = OpenAI(base_url=settings.embedding_base_url, api_key="ollama")

def main():
    question = sys.argv[1] if len(sys.argv) > 1 else "how do i make parameter optional"
    embedding = client.embeddings.create(model=settings.embedding_model, input=[question]).data[0].embedding
    vector_literal = str(embedding)

    dsn = settings.database_url.replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute("SET enable_seqscan = off")
            cur.execute(
                "EXPLAIN ANALYZE SELECT id FROM chunks ORDER BY embedding <=> %s::vector LIMIT 5",
                (vector_literal,),
            )
            for(line,) in cur.fetchall():
                print(line)

if __name__ == "__main__":
    main()