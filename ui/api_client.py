"""Thin HTTP client for the Agentic Project Management API, used by the Streamlit UI."""

import json
from collections.abc import Iterator
from typing import Any

import httpx


class ApiError(Exception):
    """An API call failed; `detail` is a message that is safe to show to the user."""

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail


def _detail(response: httpx.Response) -> str:
    try:
        detail = response.json().get("detail")
    except (ValueError, AttributeError):
        detail = None
    if isinstance(detail, list):  # validation errors
        return "; ".join(str(item.get("msg", item)) for item in detail)
    return str(detail) if detail else f"Request failed ({response.status_code})"


class ApiClient:
    def __init__(self, base_url: str = "", http: httpx.Client | None = None) -> None:
        self._http = http or httpx.Client(base_url=base_url, timeout=300)
        self.token: str | None = None
        self.username: str | None = None

    @property
    def logged_in(self) -> bool:
        return self.token is not None

    def logout(self) -> None:
        self.token = None
        self.username = None

    # -- low level -----------------------------------------------------------

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        try:
            response = self._http.request(method, url, headers=self._headers(), **kwargs)
        except httpx.TransportError as exc:
            raise ApiError(0, "Cannot reach the server. Please try again later.") from exc
        if response.status_code >= 400:
            raise ApiError(response.status_code, _detail(response))
        return response

    # -- accounts ------------------------------------------------------------

    def register(self, username: str, password: str) -> None:
        self._request("POST", "/auth/register", json={"username": username, "password": password})

    def login(self, username: str, password: str) -> None:
        response = self._request(
            "POST", "/auth/login", data={"username": username, "password": password}
        )
        self.token = response.json()["access_token"]
        self.username = self._request("GET", "/me").json()["username"]

    # -- threads -------------------------------------------------------------

    def list_threads(self) -> list[dict]:
        return self._request("GET", "/threads").json()

    def create_thread(self, title: str) -> dict:
        return self._request("POST", "/threads", json={"title": title}).json()

    def delete_thread(self, thread_id: str) -> None:
        self._request("DELETE", f"/threads/{thread_id}")

    # -- documents and messages ----------------------------------------------

    def list_documents(self, thread_id: str) -> list[dict]:
        return self._request("GET", f"/threads/{thread_id}/documents").json()

    def upload(self, thread_id: str, filename: str, content: bytes) -> dict:
        response = self._request(
            "POST", f"/threads/{thread_id}/documents", files={"file": (filename, content)}
        )
        return response.json()

    def list_messages(self, thread_id: str) -> list[dict]:
        return self._request("GET", f"/threads/{thread_id}/messages").json()

    def stream_chat(self, thread_id: str, content: str) -> Iterator[dict]:
        """Yield the server events (status, sources, token, done, error) of one answer."""
        try:
            with self._http.stream(
                "POST",
                f"/threads/{thread_id}/messages",
                json={"content": content},
                headers=self._headers(),
            ) as response:
                if response.status_code >= 400:
                    response.read()
                    raise ApiError(response.status_code, _detail(response))
                for line in response.iter_lines():
                    if line:
                        yield json.loads(line)
        except httpx.TransportError as exc:
            raise ApiError(0, "Cannot reach the server. Please try again later.") from exc
