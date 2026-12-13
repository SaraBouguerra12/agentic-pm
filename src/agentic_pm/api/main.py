import logging
import re
import tempfile
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends, FastAPI, HTTPException, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, Field, field_validator

from agentic_pm.app_store import AppStore, Message, Thread, User, UserExistsError
from agentic_pm.auth import (
    DUMMY_HASH,
    create_token,
    decode_token,
    hash_password,
    verify_password,
)
from agentic_pm.chat import stream_reply
from agentic_pm.config import Settings, get_settings
from agentic_pm.ingestion import ingest_file
from agentic_pm.ingestion.parser import (
    SUPPORTED_EXTENSIONS,
    EmptyDocumentError,
    InvalidDocumentError,
)
from agentic_pm.kb_store import KnowledgeStore
from agentic_pm.rag_store import DocumentInfo, SpecStore

logger = logging.getLogger("agentic_pm.api")

_USERNAME = re.compile(r"^[a-z0-9_.-]{3,32}$")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


class RegisterRequest(BaseModel):
    username: str
    password: str = Field(min_length=8, max_length=128)

    @field_validator("username")
    @classmethod
    def normalise_username(cls, value: str) -> str:
        value = value.strip().lower()
        if not _USERNAME.match(value):
            raise ValueError("username must be 3-32 characters: letters, digits, '_', '.', '-'")
        return value


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ThreadCreate(BaseModel):
    title: str = Field(default="New thread", min_length=1, max_length=120)


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class UploadResult(BaseModel):
    filename: str
    chunks: int


def get_current_user(request: Request, token: str = Depends(oauth2_scheme)) -> User:
    unauthorized = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        user_id = UUID(decode_token(token, request.app.state.settings.jwt_secret))
    except (jwt.PyJWTError, ValueError) as exc:
        raise unauthorized from exc
    user = request.app.state.store.get_user(user_id)
    if user is None:
        raise unauthorized
    return user


def owned_thread(request: Request, user: User, thread_id: UUID) -> Thread:
    thread = request.app.state.store.get_thread(user.id, thread_id)
    if thread is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Thread not found")
    return thread


def create_app(
    settings: Settings | None = None,
    store: AppStore | None = None,
    spec_store: SpecStore | None = None,
    kb_store: KnowledgeStore | None = None,
    llm: Any = None,
) -> FastAPI:
    settings = settings or get_settings()
    if len(settings.jwt_secret) < 32:
        raise RuntimeError("JWT_SECRET must be set to a random value of at least 32 characters")

    store = store or AppStore(settings.database_url)
    if spec_store is None or kb_store is None:
        from agentic_pm.embeddings import get_embeddings

        embeddings = get_embeddings()
        spec_store = spec_store or SpecStore(
            settings.database_url, embeddings, dim=settings.embedding_dim
        )
        kb_store = kb_store or KnowledgeStore(
            settings.database_url, embeddings, dim=settings.embedding_dim
        )

    @lru_cache
    def get_llm() -> Any:
        if llm is not None:
            return llm
        from agentic_pm.llm import get_llm as build_llm

        return build_llm()

    def make_callbacks(user_id: str, thread_id: str) -> list[Any]:
        if not (settings.langfuse_public_key and settings.langfuse_secret_key):
            return []
        from agentic_pm.tracing import get_langfuse_handler

        return [get_langfuse_handler(user_id=user_id, session_id=thread_id, tags=["chat"])]

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        store.init_schema()
        spec_store.init_schema()
        kb_store.init_schema()
        yield

    app = FastAPI(title="Agentic Project Management", lifespan=lifespan)
    app.state.settings = settings
    app.state.store = store
    app.state.spec_store = spec_store

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    # -- authentication ------------------------------------------------------

    @app.post("/auth/register", status_code=status.HTTP_201_CREATED)
    def register(body: RegisterRequest) -> dict[str, str]:
        try:
            user = store.create_user(body.username, hash_password(body.password))
        except UserExistsError as exc:
            raise HTTPException(status.HTTP_409_CONFLICT, "Username already taken") from exc
        return {"id": str(user.id), "username": user.username}

    @app.post("/auth/login", response_model=TokenResponse)
    def login(form: OAuth2PasswordRequestForm = Depends()) -> TokenResponse:
        found = store.get_credentials(form.username.strip().lower())
        stored_hash = found[1] if found else DUMMY_HASH
        password_ok = verify_password(form.password, stored_hash)
        if found is None or not password_ok:
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED,
                "Incorrect username or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        token = create_token(str(found[0].id), settings.jwt_secret, settings.jwt_expire_minutes)
        return TokenResponse(access_token=token)

    @app.get("/me")
    def me(user: User = Depends(get_current_user)) -> dict[str, str]:
        return {"id": str(user.id), "username": user.username}

    # -- threads -------------------------------------------------------------

    @app.post("/threads", status_code=status.HTTP_201_CREATED, response_model=Thread)
    def create_thread(body: ThreadCreate, user: User = Depends(get_current_user)) -> Thread:
        return store.create_thread(user.id, body.title)

    @app.get("/threads", response_model=list[Thread])
    def list_threads(user: User = Depends(get_current_user)) -> list[Thread]:
        return store.list_threads(user.id)

    @app.get("/threads/{thread_id}", response_model=Thread)
    def get_thread(
        thread_id: UUID, request: Request, user: User = Depends(get_current_user)
    ) -> Thread:
        return owned_thread(request, user, thread_id)

    @app.delete("/threads/{thread_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_thread(
        thread_id: UUID, request: Request, user: User = Depends(get_current_user)
    ) -> None:
        thread = owned_thread(request, user, thread_id)
        if thread.project_id:
            spec_store.delete_project(str(user.id), thread.project_id)
        store.delete_thread(user.id, thread.id)

    # -- documents -----------------------------------------------------------

    @app.post(
        "/threads/{thread_id}/documents",
        status_code=status.HTTP_201_CREATED,
        response_model=UploadResult,
    )
    def upload_document(
        thread_id: UUID,
        file: UploadFile,
        request: Request,
        user: User = Depends(get_current_user),
    ) -> UploadResult:
        thread = owned_thread(request, user, thread_id)

        filename = Path(file.filename or "").name[:200]
        suffix = Path(filename).suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
            raise HTTPException(
                status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, f"Unsupported file type. Allowed: {allowed}"
            )

        limit = settings.max_upload_mb * 1024 * 1024
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / f"upload{suffix}"
            size = 0
            with path.open("wb") as out:
                while block := file.file.read(1024 * 1024):
                    size += len(block)
                    if size > limit:
                        raise HTTPException(
                            status.HTTP_413_CONTENT_TOO_LARGE,
                            f"File larger than {settings.max_upload_mb} MB",
                        )
                    out.write(block)
            try:
                chunks = ingest_file(path)
            except EmptyDocumentError as exc:
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_CONTENT, "The document contains no text"
                ) from exc
            except InvalidDocumentError as exc:
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    "The file content does not match its extension",
                ) from exc
            except Exception as exc:
                logger.exception("Could not parse upload %s", filename)
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_CONTENT, "Could not read this document"
                ) from exc

        project_id = thread.project_id
        if project_id is None:
            project_id = spec_store.get_or_create_project(str(user.id), str(thread.id))
            store.set_thread_project(user.id, thread.id, project_id)
        spec_store.add_document(str(user.id), project_id, filename, chunks)
        return UploadResult(filename=filename, chunks=len(chunks))

    @app.get("/threads/{thread_id}/documents", response_model=list[DocumentInfo])
    def list_documents(
        thread_id: UUID, request: Request, user: User = Depends(get_current_user)
    ) -> list[DocumentInfo]:
        thread = owned_thread(request, user, thread_id)
        if thread.project_id is None:
            return []
        return spec_store.list_documents(str(user.id), thread.project_id)

    # -- chat ----------------------------------------------------------------

    @app.get("/threads/{thread_id}/messages", response_model=list[Message])
    def list_messages(
        thread_id: UUID, request: Request, user: User = Depends(get_current_user)
    ) -> list[Message]:
        owned_thread(request, user, thread_id)
        return store.list_messages(user.id, thread_id)

    @app.post("/threads/{thread_id}/messages")
    def post_message(
        thread_id: UUID,
        body: MessageCreate,
        request: Request,
        user: User = Depends(get_current_user),
    ) -> StreamingResponse:
        thread = owned_thread(request, user, thread_id)
        store.add_message(user.id, thread.id, "user", body.content)
        events = stream_reply(
            store=store,
            spec_store=spec_store,
            kb_store=kb_store,
            get_llm=get_llm,
            make_callbacks=make_callbacks,
            settings=settings,
            user=user,
            thread=thread,
            question=body.content,
        )
        return StreamingResponse(events, media_type="application/x-ndjson")

    return app
