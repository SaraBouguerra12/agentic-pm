from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from uuid import UUID

import psycopg
from langchain_core.embeddings import Embeddings
from pgvector import Vector
from pgvector.psycopg import register_vector
from psycopg import sql
from pydantic import BaseModel

from agentic_pm.ingestion.models import Chunk


class ProjectNotFoundError(LookupError):
    """The project does not exist or does not belong to this user."""


class SearchHit(BaseModel):
    filename: str
    section_number: str | None
    section_path: list[str]
    text: str
    has_table: bool
    score: float


class DocumentInfo(BaseModel):
    filename: str
    chunks: int
    created_at: datetime


class SpecStore:
    """Per-user, per-project storage and semantic search of specification chunks."""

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

    # -- connection helpers -------------------------------------------------

    def _set_path(self, conn: psycopg.Connection) -> None:
        query = sql.SQL("SET search_path TO {}, public").format(sql.Identifier(self._schema))
        conn.execute(query)

    @contextmanager
    def _connect(self) -> Iterator[psycopg.Connection]:
        with psycopg.connect(self._url) as conn:
            self._set_path(conn)
            register_vector(conn)
            yield conn

    def _assert_owner(self, conn: psycopg.Connection, owner_id: str, project_id: UUID) -> None:
        row = conn.execute(
            "SELECT 1 FROM projects WHERE id = %s AND owner_id = %s", (project_id, owner_id)
        ).fetchone()
        if row is None:
            raise ProjectNotFoundError(str(project_id))

    # -- schema -------------------------------------------------------------

    def init_schema(self) -> None:
        with psycopg.connect(self._url) as conn:
            conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
            conn.execute(
                sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(self._schema))
            )
            self._set_path(conn)
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS projects (
                    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                    owner_id text NOT NULL,
                    name text NOT NULL,
                    created_at timestamptz NOT NULL DEFAULT now(),
                    UNIQUE (owner_id, name)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                    project_id uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                    filename text NOT NULL,
                    created_at timestamptz NOT NULL DEFAULT now(),
                    UNIQUE (project_id, filename)
                )
                """
            )
            conn.execute(
                sql.SQL(
                    """
                    CREATE TABLE IF NOT EXISTS spec_chunks (
                        id bigserial PRIMARY KEY,
                        document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                        project_id uuid NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                        chunk_order int NOT NULL,
                        section_number text,
                        section_path text[] NOT NULL,
                        text text NOT NULL,
                        has_table boolean NOT NULL DEFAULT false,
                        embedding vector({dim}) NOT NULL
                    )
                    """
                ).format(dim=sql.Literal(self._dim))
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS spec_chunks_project_idx ON spec_chunks (project_id)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS spec_chunks_embedding_idx "
                "ON spec_chunks USING hnsw (embedding vector_cosine_ops)"
            )

    def drop_schema(self) -> None:
        if self._schema == "public":
            raise ValueError("Refusing to drop the public schema")
        with psycopg.connect(self._url) as conn:
            conn.execute(
                sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(self._schema))
            )

    # -- projects and documents ---------------------------------------------

    def get_or_create_project(self, owner_id: str, name: str) -> UUID:
        with self._connect() as conn:
            row = conn.execute(
                """
                INSERT INTO projects (owner_id, name) VALUES (%s, %s)
                ON CONFLICT (owner_id, name) DO UPDATE SET name = EXCLUDED.name
                RETURNING id
                """,
                (owner_id, name),
            ).fetchone()
        return row[0]

    def add_document(
        self, owner_id: str, project_id: UUID, filename: str, chunks: list[Chunk]
    ) -> int:
        """Index a document; re-indexing the same filename replaces the old version."""
        if not chunks:
            raise ValueError("No chunks to index")
        with self._connect() as conn:
            self._assert_owner(conn, owner_id, project_id)

        vectors = self._embeddings.embed_documents([c.with_context() for c in chunks])
        for vector in vectors:
            if len(vector) != self._dim:
                raise ValueError(
                    f"Embedding has {len(vector)} dimensions but the store expects {self._dim}. "
                    "Check EMBEDDING_MODEL and EMBEDDING_DIM."
                )

        with self._connect() as conn:
            self._assert_owner(conn, owner_id, project_id)
            conn.execute(
                "DELETE FROM documents WHERE project_id = %s AND filename = %s",
                (project_id, filename),
            )
            document_id = conn.execute(
                "INSERT INTO documents (project_id, filename) VALUES (%s, %s) RETURNING id",
                (project_id, filename),
            ).fetchone()[0]
            rows = [
                (
                    document_id,
                    project_id,
                    chunk.order,
                    chunk.section_number,
                    chunk.section_path,
                    chunk.text,
                    chunk.has_table,
                    Vector(vector),
                )
                for chunk, vector in zip(chunks, vectors, strict=True)
            ]
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO spec_chunks
                        (document_id, project_id, chunk_order, section_number,
                         section_path, text, has_table, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    rows,
                )
        return len(chunks)

    def search(self, owner_id: str, project_id: UUID, query: str, k: int = 5) -> list[SearchHit]:
        vector = Vector(self._embeddings.embed_query(query))
        with self._connect() as conn:
            self._assert_owner(conn, owner_id, project_id)
            rows = conn.execute(
                """
                SELECT d.filename, c.section_number, c.section_path, c.text, c.has_table,
                       1 - (c.embedding <=> %s) AS score
                FROM spec_chunks c
                JOIN documents d ON d.id = c.document_id
                WHERE c.project_id = %s
                ORDER BY c.embedding <=> %s
                LIMIT %s
                """,
                (vector, project_id, vector, k),
            ).fetchall()
        return [
            SearchHit(
                filename=r[0],
                section_number=r[1],
                section_path=r[2],
                text=r[3],
                has_table=r[4],
                score=float(r[5]),
            )
            for r in rows
        ]

    def count_chunks(self, owner_id: str, project_id: UUID) -> int:
        with self._connect() as conn:
            self._assert_owner(conn, owner_id, project_id)
            return conn.execute(
                "SELECT count(*) FROM spec_chunks WHERE project_id = %s", (project_id,)
            ).fetchone()[0]

    def delete_project(self, owner_id: str, project_id: UUID) -> None:
        with self._connect() as conn:
            self._assert_owner(conn, owner_id, project_id)
            conn.execute("DELETE FROM projects WHERE id = %s", (project_id,))

    def list_documents(self, owner_id: str, project_id: UUID) -> list[DocumentInfo]:
        with self._connect() as conn:
            self._assert_owner(conn, owner_id, project_id)
            rows = conn.execute(
                """
                SELECT d.filename, count(c.id), d.created_at
                FROM documents d
                LEFT JOIN spec_chunks c ON c.document_id = d.id
                WHERE d.project_id = %s
                GROUP BY d.id
                ORDER BY d.created_at
                """,
                (project_id,),
            ).fetchall()
        return [DocumentInfo(filename=r[0], chunks=r[1], created_at=r[2]) for r in rows]
