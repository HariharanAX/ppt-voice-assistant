from __future__ import annotations

import uuid
from typing import Sequence

from sentence_transformers import SentenceTransformer

from src.db import get_conn


VECTOR_DIM = 768
_LOCAL_MODEL_NAME = "all-MiniLM-L6-v2"
_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(_LOCAL_MODEL_NAME)
    return _model


def _to_fixed_dim(values: Sequence[float], dim: int = VECTOR_DIM) -> list[float]:
    vector = list(values[:dim])
    if len(vector) < dim:
        vector.extend([0.0] * (dim - len(vector)))
    return vector


def embed_texts(api_key: str, base_url: str, model: str, texts: Sequence[str]) -> list[list[float]]:
    st_model = _get_model()
    safe_texts = [t or " " for t in texts]
    embeddings = st_model.encode(safe_texts, show_progress_bar=False)
    return [_to_fixed_dim(emb.tolist()) for emb in embeddings]


def embed_query(api_key: str, base_url: str, model: str, text: str) -> list[float]:
    st_model = _get_model()
    embedding = st_model.encode(text or " ", show_progress_bar=False)
    return _to_fixed_dim(embedding.tolist())


def _vector_literal(values: Sequence[float]) -> str:
    return "[" + ",".join(f"{v:.8f}" for v in values) + "]"


def insert_slide_and_chunks(
    database_url: str,
    presentation_id: str,
    slide_index: int,
    slide_title: str | None,
    slide_text: str,
    image_path: str,
    slide_embedding: Sequence[float],
    chunks: Sequence[str],
    chunk_embeddings: Sequence[Sequence[float]],
) -> None:
    slide_id = str(uuid.uuid4())
    with get_conn(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO slides (id, presentation_id, slide_index, slide_title, slide_text, image_path, embedding)
                VALUES (%s, %s, %s, %s, %s, %s, %s::vector)
                ON CONFLICT (presentation_id, slide_index)
                DO UPDATE SET slide_title = EXCLUDED.slide_title,
                              slide_text = EXCLUDED.slide_text,
                              image_path = EXCLUDED.image_path,
                              embedding = EXCLUDED.embedding
                RETURNING id
                """,
                (
                    slide_id,
                    presentation_id,
                    slide_index,
                    slide_title,
                    slide_text,
                    image_path,
                    _vector_literal(slide_embedding),
                ),
            )
            returned = cur.fetchone()
            assert returned is not None
            slide_id = returned[0]

            cur.execute("DELETE FROM chunks WHERE slide_id = %s", (slide_id,))
            for idx, (chunk, emb) in enumerate(zip(chunks, chunk_embeddings, strict=False), start=1):
                cur.execute(
                    """
                    INSERT INTO chunks (id, slide_id, chunk_text, chunk_order, embedding)
                    VALUES (%s, %s, %s, %s, %s::vector)
                    """,
                    (str(uuid.uuid4()), slide_id, chunk, idx, _vector_literal(emb)),
                )


def query_chunks_for_slide(
    database_url: str,
    api_key: str,
    base_url: str,
    embedding_model: str,
    presentation_id: str,
    slide_index: int,
    question: str,
    top_k: int = 4,
    fallback_neighbors: int = 1,
) -> list[tuple[int, str, float]]:
    query_embedding = embed_query(api_key, base_url, embedding_model, question)
    vec = _vector_literal(query_embedding)
    with get_conn(database_url) as conn:
        with conn.cursor() as cur:
            if fallback_neighbors < 0:
                # Full-deck mode: retrieve from all slides in the presentation.
                cur.execute(
                    """
                    SELECT s.slide_index,
                           c.chunk_text,
                           (c.embedding <=> %s::vector) AS distance
                    FROM chunks c
                    JOIN slides s ON s.id = c.slide_id
                    WHERE s.presentation_id = %s
                    ORDER BY distance ASC
                    LIMIT %s
                    """,
                    (vec, presentation_id, top_k),
                )
            else:
                cur.execute(
                    """
                    WITH target_slide AS (
                        SELECT id FROM slides WHERE presentation_id = %s AND slide_index = %s
                    ),
                    candidate AS (
                        SELECT c.chunk_text,
                               s.slide_index,
                               (c.embedding <=> %s::vector) AS distance
                        FROM chunks c
                        JOIN slides s ON s.id = c.slide_id
                        WHERE s.presentation_id = %s
                          AND (
                            s.id IN (SELECT id FROM target_slide)
                            OR s.slide_index BETWEEN %s AND %s
                          )
                        ORDER BY distance ASC
                        LIMIT %s
                    )
                    SELECT slide_index, chunk_text, distance FROM candidate
                    """,
                    (
                        presentation_id,
                        slide_index,
                        vec,
                        presentation_id,
                        max(1, slide_index - fallback_neighbors),
                        slide_index + fallback_neighbors,
                        top_k,
                    ),
                )
            return [(row[0], row[1], float(row[2])) for row in cur.fetchall()]


def semantic_slide_match(
    database_url: str,
    api_key: str,
    base_url: str,
    embedding_model: str,
    presentation_id: str,
    text: str,
    top_k: int = 3,
) -> list[tuple[int, float]]:
    query_embedding = embed_query(api_key, base_url, embedding_model, text)
    vec = _vector_literal(query_embedding)
    with get_conn(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT slide_index, (embedding <=> %s::vector) AS distance
                FROM slides
                WHERE presentation_id = %s
                ORDER BY distance ASC
                LIMIT %s
                """,
                (vec, presentation_id, top_k),
            )
            return [(row[0], float(row[1])) for row in cur.fetchall()]
