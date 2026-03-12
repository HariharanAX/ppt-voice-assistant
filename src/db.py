from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

import psycopg


SCHEMA_SQL = """
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS presentations (
  id UUID PRIMARY KEY,
  filename TEXT NOT NULL,
  title TEXT,
  uploaded_at TIMESTAMP NOT NULL DEFAULT NOW(),
  status TEXT NOT NULL CHECK (status IN ('processing', 'ready', 'failed'))
);

CREATE TABLE IF NOT EXISTS slides (
  id UUID PRIMARY KEY,
  presentation_id UUID NOT NULL REFERENCES presentations(id) ON DELETE CASCADE,
  slide_index INT NOT NULL,
  slide_title TEXT,
  slide_text TEXT NOT NULL,
  image_path TEXT NOT NULL,
  embedding VECTOR(768),
  UNIQUE (presentation_id, slide_index)
);

CREATE TABLE IF NOT EXISTS chunks (
  id UUID PRIMARY KEY,
  slide_id UUID NOT NULL REFERENCES slides(id) ON DELETE CASCADE,
  chunk_text TEXT NOT NULL,
  chunk_order INT NOT NULL,
  embedding VECTOR(768)
);

CREATE INDEX IF NOT EXISTS idx_slides_presentation_id ON slides(presentation_id);
CREATE INDEX IF NOT EXISTS idx_chunks_slide_id ON chunks(slide_id);
CREATE INDEX IF NOT EXISTS idx_slide_embedding ON slides USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS idx_chunk_embedding ON chunks USING hnsw (embedding vector_cosine_ops);
"""


def ensure_db(database_url: str) -> None:
    with psycopg.connect(database_url, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(SCHEMA_SQL)


@contextmanager
def get_conn(database_url: str) -> Iterator[psycopg.Connection]:
    conn = psycopg.connect(database_url, autocommit=True)
    try:
        yield conn
    finally:
        conn.close()
