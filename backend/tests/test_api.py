def test_health_and_status(client):
    assert client.get("/api/health").json()["status"] == "ok"
    status = client.get("/api/status").json()
    assert status["database"] == "ok"
    assert status["documents"] >= 4
    assert status["memory_chunks"] >= 4
    assert status["embedding_backend"] == "hash"
    assert status["providers"]["openai"]["configured"] is False
    assert status["providers"]["llama"]["reachable"] is False


def test_seed_search_finds_chromadb_memory(client):
    hits = client.post("/api/memory/search", json={"query": "ChromaDB semantic memory", "k": 5}).json()["hits"]
    assert hits
    assert any("ChromaDB" in hit["title"] or "ChromaDB" in hit["excerpt"] for hit in hits)


def test_ingest_search_and_delete(client):
    token = "zephyr-ledger-441"
    created = client.post(
        "/api/documents",
        json={
            "title": "Zephyr ledger",
            "content": f"The zephyr ledger records {token} as a routing example for local models.",
            "source": "test",
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["chunk_count"] >= 1
    hits = client.post("/api/memory/search", json={"query": token, "k": 10}).json()["hits"]
    assert any(hit["document_id"] == body["id"] for hit in hits)

    assert client.delete(f"/api/documents/{body['id']}").status_code == 204
    hits = client.post("/api/memory/search", json={"query": token, "k": 10}).json()["hits"]
    assert all(hit["document_id"] != body["id"] for hit in hits)


def test_retrieval_run_persists_the_turn(client):
    session = client.post("/api/sessions", json={"title": "New research"}).json()
    response = client.post(
        f"/api/sessions/{session['id']}/run",
        json={"content": "What does our memory say about ChromaDB?"},
    )
    assert response.status_code == 200
    assert "event: done" in response.text
    assert "event: error" not in response.text
    messages = client.get(f"/api/sessions/{session['id']}/messages").json()
    assert [item["role"] for item in messages] == ["user", "assistant"]
    assert messages[1]["model"] == "retrieval-only"
    assert messages[1]["trace"]["sources"]
    refreshed = client.get(f"/api/sessions/{session['id']}").json()
    assert refreshed["title"].startswith("What does our memory")


def test_blank_message_is_rejected(client):
    session = client.post("/api/sessions", json={}).json()
    response = client.post(f"/api/sessions/{session['id']}/run", json={"content": "   "})
    assert response.status_code == 422


def test_session_delete(client):
    created = client.post("/api/sessions", json={"title": "Quarterly brief"}).json()
    listed = client.get("/api/sessions").json()
    assert any(item["id"] == created["id"] for item in listed)
    assert client.delete(f"/api/sessions/{created['id']}").status_code == 204
    listed = client.get("/api/sessions").json()
    assert all(item["id"] != created["id"] for item in listed)


def test_forced_openai_without_a_key_returns_an_error_event(client):
    from app.config import get_settings

    settings = get_settings()
    original = settings.routing_mode
    settings.routing_mode = "openai"
    try:
        session = client.post("/api/sessions", json={"title": "Forced"}).json()
        response = client.post(
            f"/api/sessions/{session['id']}/run",
            json={"content": "Plan the evaluation"},
        )
    finally:
        settings.routing_mode = original
    assert "event: error" in response.text
    assert "OPENAI_API_KEY" in response.text
