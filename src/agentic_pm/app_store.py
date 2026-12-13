from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from uuid import UUID

import psycopg
from psycopg import errors, sql
from pydantic import BaseModel


class UserExistsError(ValueError):
    """A user with this username already exists."""


class User(BaseModel):
    id: UUID
    username: str
    created_at: datetime


class Thread(BaseModel):
    id: UUID
    title: str
    created_at: datetime
    project_id: UUID | None = None


class Message(BaseModel):
    id: int
    role: str
    content: str
    created_at: datetime


class AppStore:
    """Application data: user accounts and conversation threads, isolated per user."""

    def __init__(self, database_url: str, schema: str = "public") -> None:
        self._url = database_url
        self._schema = schema

    @contextmanager
    def _connect(self) -> Iterator[psycopg.Connection]:
        with psycopg.connect(self._url) as conn:
            conn.execute(
                sql.SQL("SET search_path TO {}, public").format(sql.Identifier(self._schema))
            )
            yield conn

    def init_schema(self) -> None:
        with psycopg.connect(self._url) as conn:
            conn.execute(
                sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(self._schema))
            )
            conn.execute(
                sql.SQL("SET search_path TO {}, public").format(sql.Identifier(self._schema))
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                    username text NOT NULL UNIQUE,
                    password_hash text NOT NULL,
                    created_at timestamptz NOT NULL DEFAULT now()
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS threads (
                    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
                    owner_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    title text NOT NULL,
                    project_id uuid,
                    created_at timestamptz NOT NULL DEFAULT now()
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS threads_owner_idx ON threads (owner_id)")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id bigserial PRIMARY KEY,
                    thread_id uuid NOT NULL REFERENCES threads(id) ON DELETE CASCADE,
                    role text NOT NULL CHECK (role IN ('user', 'assistant')),
                    content text NOT NULL,
                    created_at timestamptz NOT NULL DEFAULT now()
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS messages_thread_idx ON messages (thread_id, id)"
            )

    def drop_schema(self) -> None:
        if self._schema == "public":
            raise ValueError("Refusing to drop the public schema")
        with psycopg.connect(self._url) as conn:
            conn.execute(
                sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(self._schema))
            )

    # -- users ---------------------------------------------------------------

    def create_user(self, username: str, password_hash: str) -> User:
        try:
            with self._connect() as conn:
                row = conn.execute(
                    """
                    INSERT INTO users (username, password_hash) VALUES (%s, %s)
                    RETURNING id, username, created_at
                    """,
                    (username, password_hash),
                ).fetchone()
        except errors.UniqueViolation as exc:
            raise UserExistsError(username) from exc
        return User(id=row[0], username=row[1], created_at=row[2])

    def get_credentials(self, username: str) -> tuple[User, str] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, username, created_at, password_hash FROM users WHERE username = %s",
                (username,),
            ).fetchone()
        if row is None:
            return None
        return User(id=row[0], username=row[1], created_at=row[2]), row[3]

    def get_user(self, user_id: UUID) -> User | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, username, created_at FROM users WHERE id = %s", (user_id,)
            ).fetchone()
        return None if row is None else User(id=row[0], username=row[1], created_at=row[2])

    # -- threads -------------------------------------------------------------

    def create_thread(self, owner_id: UUID, title: str) -> Thread:
        with self._connect() as conn:
            row = conn.execute(
                """
                INSERT INTO threads (owner_id, title) VALUES (%s, %s)
                RETURNING id, title, created_at, project_id
                """,
                (owner_id, title),
            ).fetchone()
        return Thread(id=row[0], title=row[1], created_at=row[2], project_id=row[3])

    def list_threads(self, owner_id: UUID) -> list[Thread]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, title, created_at, project_id FROM threads
                WHERE owner_id = %s ORDER BY created_at DESC
                """,
                (owner_id,),
            ).fetchall()
        return [Thread(id=r[0], title=r[1], created_at=r[2], project_id=r[3]) for r in rows]

    def get_thread(self, owner_id: UUID, thread_id: UUID) -> Thread | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, title, created_at, project_id FROM threads
                WHERE id = %s AND owner_id = %s
                """,
                (thread_id, owner_id),
            ).fetchone()
        if row is None:
            return None
        return Thread(id=row[0], title=row[1], created_at=row[2], project_id=row[3])

    def delete_thread(self, owner_id: UUID, thread_id: UUID) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM threads WHERE id = %s AND owner_id = %s", (thread_id, owner_id)
            )
            return cur.rowcount > 0

    def set_thread_project(self, owner_id: UUID, thread_id: UUID, project_id: UUID) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE threads SET project_id = %s WHERE id = %s AND owner_id = %s",
                (project_id, thread_id, owner_id),
            )

    # -- messages ------------------------------------------------------------

    def add_message(
        self, owner_id: UUID, thread_id: UUID, role: str, content: str
    ) -> Message | None:
        """Append a message to a thread the user owns; return None for any other thread."""
        with self._connect() as conn:
            row = conn.execute(
                """
                INSERT INTO messages (thread_id, role, content)
                SELECT id, %s, %s FROM threads WHERE id = %s AND owner_id = %s
                RETURNING id, role, content, created_at
                """,
                (role, content, thread_id, owner_id),
            ).fetchone()
        if row is None:
            return None
        return Message(id=row[0], role=row[1], content=row[2], created_at=row[3])

    def list_messages(self, owner_id: UUID, thread_id: UUID) -> list[Message]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT m.id, m.role, m.content, m.created_at
                FROM messages m JOIN threads t ON t.id = m.thread_id
                WHERE m.thread_id = %s AND t.owner_id = %s
                ORDER BY m.id
                """,
                (thread_id, owner_id),
            ).fetchall()
        return [Message(id=r[0], role=r[1], content=r[2], created_at=r[3]) for r in rows]
