from __future__ import annotations

from src.rag import answer_with_navigation, get_current_slide_context


def test_current_slide_context_scope(monkeypatch) -> None:
    captured = {}

    def fake_query(database_url, api_key, base_url, embedding_model, presentation_id, slide_index, question, top_k, fallback_neighbors):
        captured["slide_index"] = slide_index
        captured["top_k"] = top_k
        captured["fallback_neighbors"] = fallback_neighbors
        return [(slide_index, "content", 0.1)]

    monkeypatch.setattr("src.rag.query_chunks_for_slide", fake_query)
    rows = get_current_slide_context("db", "key", "http://localhost", "text-embedding-3-small", "pid", 7, "What is this?")

    assert rows[0][0] == 7
    assert captured["top_k"] == 4
    assert captured["fallback_neighbors"] == 1


def test_answer_with_navigation(monkeypatch) -> None:
    captured = {}

    def fake_semantic(database_url, api_key, base_url, embedding_model, presentation_id, text):
        return [(3, 0.25)]  # slide 3, distance 0.25 → confidence 0.75

    def fake_answer(question, database_url, api_key, base_url, chat_model, embedding_model, presentation_id, slide_index):
        captured["slide_index"] = slide_index
        return "Test answer"

    monkeypatch.setattr("src.rag.semantic_slide_match", fake_semantic)
    monkeypatch.setattr("src.rag.answer_current_slide", fake_answer)

    slide, answer, confidence = answer_with_navigation(
        "What is this?", "db", "key", "http://localhost", "chat-model",
        "text-embedding-3-small", "pid",
    )

    assert slide == 3
    assert captured["slide_index"] == 3
    assert answer == "Test answer"
    assert confidence == 0.75
