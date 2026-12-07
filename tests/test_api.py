from app.config import settings


def test_ask_without_key_is_401(client):
    r = client.post("/ask", json={"question": "anything"})
    assert r.status_code == 401


def test_ask_with_wrong_key_is_401(client):
    r = client.post("/ask", json={"question": "anything"}, headers={"X-API-Key": "wrong-key"})
    assert r.status_code == 401


def test_ask_blank_question_is_422(client):
    r = client.post("/ask", json={"question": "   "}, headers={"X-API-Key": settings.api_key})
    assert r.status_code == 422


def test_ask_too_long_question_is_422(client):
    r = client.post("/ask", json={"question": "a" * 501}, headers={"X-API-Key": settings.api_key})
    assert r.status_code == 422


def test_ask_offtopic_question_is_declined_below_threshold(client):
    # Off-topic relative to the tiny CORS/widgets/gadgets/long-code fixture corpus —
    # never gets a top_score anywhere near SEARCH_THRESHOLD, so this never reaches
    # the answer model.
    r = client.post(
        "/ask",
        json={"question": "what is the capital of Australia"},
        headers={"X-API-Key": settings.api_key},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["found"] is False
    assert body["top_score"] < settings.search_threshold
