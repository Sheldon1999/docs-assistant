"""End-to-end eval of POST /ask: both gates, real app code.

Real questions should be answered with a citation to the expected page; off-topic
questions must never get an answer. Usage: SEARCH_THRESHOLD=0.40 python -m scripts.eval_ask
"""
import json
import logging
import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

EVAL_DIR = Path(__file__).resolve().parent.parent / "eval"


def main():
    logging.disable(logging.WARNING)
    real = json.loads((EVAL_DIR / "questions.json").read_text())
    offtopic = json.loads((EVAL_DIR / "offtopic.json").read_text())
    client = TestClient(app)

    answered = cited_expected = leaked = model_calls = 0
    started = time.perf_counter()
    print(f"SEARCH_THRESHOLD={settings.search_threshold}\n")
    for group, items in (("real", real), ("offtopic", offtopic)):
        for item in items:
            body = client.post("/ask", json={"question": item["question"]}, headers={"X-API-Key": settings.api_key}).json()
            reached_model = body["top_score"] >= settings.search_threshold
            model_calls += reached_model
            paths = [c["path"] for c in body["citations"]]
            if group == "real":
                answered += body["found"]
                cited_expected += any(p in paths for p in item["paths"])
            else:
                leaked += body["found"]
            gate = "model" if reached_model else "search"
            outcome = "ANSWERED" if body["found"] else f"declined ({gate})"
            print(f"{group:8} {body['top_score']:.3f}  {outcome:18} {item['question'][:70]}")

    print(f"\nreal answered:               {answered}/{len(real)}")
    print(f"real citing expected page:   {cited_expected}/{len(real)}")
    print(f"off-topic answered (leaks):  {leaked}/{len(offtopic)}")
    print(f"model calls:                 {model_calls}/{len(real) + len(offtopic)}")
    print(f"total time:                  {time.perf_counter() - started:.0f}s")


if __name__ == "__main__":
    main()
