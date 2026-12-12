from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
from langchain_core.embeddings import Embeddings
from pgvector import Vector
from pgvector.psycopg import register_vector
from psycopg import sql
from pydantic import BaseModel

from agentic_pm.ingestion import ingest_file


class KbHit(BaseModel):
    source: str
    section_path: list[str]
    text: str
    score: float


class KnowledgeStore:
    """Shared Scrum knowledge base: indexed guideline documents, searched by meaning."""

    def __init__(
        self,
        database_url: str,
        embeddings: Embeddings,
        dim: int = 1024,
        schema: str = "public",
    ) -> None:
        self._url = database_url
        self._embeddings = embeddings
        self._dim = dim
        self._schema = schema

    def _set_path(self, conn: psycopg.Connection) -> None:
        query = sql.SQL("SET search_path TO {}, public").format(sql.Identifier(self._schema))
        conn.execute(query)

    @contextmanager
    def _connect(self) -> Iterator[psycopg.Connection]:
        with psycopg.connect(self._url) as conn:
            self._set_path(conn)
            register_vector(conn)
            yield conn

    def init_schema(self) -> None:
        with psycopg.connect(self._url) as conn:
            conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
            conn.execute(
                sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(self._schema))
            )
            self._set_path(conn)
            conn.execute(
                sql.SQL(
                    """
                    CREATE TABLE IF NOT EXISTS kb_chunks (
                        id bigserial PRIMARY KEY,
                        source text NOT NULL,
                        chunk_order int NOT NULL,
                        section_path text[] NOT NULL,
                        text text NOT NULL,
                        embedding vector({dim}) NOT NULL
                    )
                    """
                ).format(dim=sql.Literal(self._dim))
            )
            conn.execute("CREATE INDEX IF NOT EXISTS kb_chunks_source_idx ON kb_chunks (source)")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS kb_chunks_embedding_idx "
                "ON kb_chunks USING hnsw (embedding vector_cosine_ops)"
            )

    def drop_schema(self) -> None:
        if self._schema == "public":
            raise ValueError("Refusing to drop the public schema")
        with psycopg.connect(self._url) as conn:
            conn.execute(
                sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(self._schema))
            )

    def index_directory(self, directory: str | Path) -> int:
        """Index every Markdown file of a directory; re-running replaces each source."""
        files = sorted(Path(directory).glob("*.md"))
        if not files:
            raise ValueError(f"No Markdown files found in {directory}")

        total = 0
        for path in files:
            chunks = ingest_file(path, max_chars=1200)
            vectors = self._embeddings.embed_documents([c.with_context() for c in chunks])
            for vector in vectors:
                if len(vector) != self._dim:
                    raise ValueError(
                        f"Embedding has {len(vector)} dimensions but the store expects "
                        f"{self._dim}. Check EMBEDDING_MODEL and EMBEDDING_DIM."
                    )
            with self._connect() as conn:
                conn.execute("DELETE FROM kb_chunks WHERE source = %s", (path.stem,))
                with conn.cursor() as cur:
                    cur.executemany(
                        """
                        INSERT INTO kb_chunks (source, chunk_order, section_path, text, embedding)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        [
                            (path.stem, c.order, c.section_path, c.text, Vector(v))
                            for c, v in zip(chunks, vectors, strict=True)
                        ],
                    )
            total += len(chunks)
        return total

    def sources(self) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT DISTINCT source FROM kb_chunks ORDER BY source").fetchall()
        return [r[0] for r in rows]

    def search(self, query: str, k: int = 4) -> list[KbHit]:
        vector = Vector(self._embeddings.embed_query(query))
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT source, section_path, text, 1 - (embedding <=> %s) AS score
                FROM kb_chunks
                ORDER BY embedding <=> %s
                LIMIT %s
                """,
                (vector, vector, k),
            ).fetchall()
        return [KbHit(source=r[0], section_path=r[1], text=r[2], score=float(r[3])) for r in rows]
