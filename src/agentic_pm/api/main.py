import re
from contextlib import asynccontextmanager
from uuid import UUID

import jwt
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, Field, field_validator

from agentic_pm.app_store import AppStore, Thread, User, UserExistsError
from agentic_pm.auth import (
    DUMMY_HASH,
    create_token,
    decode_token,
    hash_password,
    verify_password,
)
from agentic_pm.config import Settings, get_settings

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


def create_app(settings: Settings | None = None, store: AppStore | None = None) -> FastAPI:
    settings = settings or get_settings()
    if len(settings.jwt_secret) < 32:
        raise RuntimeError("JWT_SECRET must be set to a random value of at least 32 characters")
    store = store or AppStore(settings.database_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        store.init_schema()
        yield

    app = FastAPI(title="Agentic Project Management", lifespan=lifespan)
    app.state.settings = settings
    app.state.store = store

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/auth/register", status_code=status.HTTP_201_CREATED)
    def register(body: RegisterRequest, request: Request) -> dict[str, str]:
        try:
            user = request.app.state.store.create_user(body.username, hash_password(body.password))
        except UserExistsError as exc:
            raise HTTPException(status.HTTP_409_CONFLICT, "Username already taken") from exc
        return {"id": str(user.id), "username": user.username}

    @app.post("/auth/login", response_model=TokenResponse)
    def login(request: Request, form: OAuth2PasswordRequestForm = Depends()) -> TokenResponse:
        found = request.app.state.store.get_credentials(form.username.strip().lower())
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

    @app.post("/threads", status_code=status.HTTP_201_CREATED, response_model=Thread)
    def create_thread(
        body: ThreadCreate, request: Request, user: User = Depends(get_current_user)
    ) -> Thread:
        return request.app.state.store.create_thread(user.id, body.title)

    @app.get("/threads", response_model=list[Thread])
    def list_threads(request: Request, user: User = Depends(get_current_user)) -> list[Thread]:
        return request.app.state.store.list_threads(user.id)

    @app.get("/threads/{thread_id}", response_model=Thread)
    def get_thread(
        thread_id: UUID, request: Request, user: User = Depends(get_current_user)
    ) -> Thread:
        thread = request.app.state.store.get_thread(user.id, thread_id)
        if thread is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Thread not found")
        return thread

    @app.delete("/threads/{thread_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_thread(
        thread_id: UUID, request: Request, user: User = Depends(get_current_user)
    ) -> None:
        if not request.app.state.store.delete_thread(user.id, thread_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Thread not found")

    return app
