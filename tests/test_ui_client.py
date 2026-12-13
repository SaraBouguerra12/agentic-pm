import pytest
from api_client import ApiClient, ApiError

SPEC = b"# Library\n\n## 2.2 Loans\n\nMembers can borrow up to 5 books.\n"


@pytest.fixture
def api(client):
    """An ApiClient talking to the real API through the test client."""
    return ApiClient(http=client)


def logged_in(api, username="alice"):
    api.register(username, "correct horse battery")
    api.login(username, "correct horse battery")
    return api


def test_register_and_login_sets_the_user(api):
    logged_in(api)
    assert api.logged_in
    assert api.username == "alice"


def test_duplicate_registration_shows_a_readable_message(api):
    logged_in(api)
    with pytest.raises(ApiError) as error:
        api.register("alice", "correct horse battery")
    assert error.value.status == 409
    assert error.value.detail == "Username already taken"


def test_wrong_password_shows_a_readable_message(api):
    api.register("alice", "correct horse battery")
    with pytest.raises(ApiError) as error:
        api.login("alice", "wrong password")
    assert error.value.detail == "Incorrect username or password"
    assert not api.logged_in


def test_validation_errors_are_summarised(api):
    with pytest.raises(ApiError) as error:
        api.register("ab", "short")
    assert error.value.status == 422
    assert error.value.detail


def test_threads_documents_and_chat_round_trip(api):
    logged_in(api)
    thread = api.create_thread("Library")
    assert [t["title"] for t in api.list_threads()] == ["Library"]

    assert api.upload(thread["id"], "spec.md", SPEC)["chunks"] >= 1
    assert [d["filename"] for d in api.list_documents(thread["id"])] == ["spec.md"]

    events = list(api.stream_chat(thread["id"], "how many books can a member borrow"))
    assert events[-1]["type"] == "done"
    assert "".join(e["text"] for e in events if e["type"] == "token")
    assert [m["role"] for m in api.list_messages(thread["id"])] == ["user", "assistant"]

    api.delete_thread(thread["id"])
    assert api.list_threads() == []


def test_unsupported_upload_is_reported(api):
    logged_in(api)
    thread = api.create_thread("Library")
    with pytest.raises(ApiError) as error:
        api.upload(thread["id"], "virus.exe", b"x")
    assert error.value.status == 415


def test_expired_session_is_reported_as_401(api):
    logged_in(api)
    api.token = "not-a-valid-token"
    with pytest.raises(ApiError) as error:
        api.list_threads()
    assert error.value.status == 401


def test_chat_on_another_users_thread_is_refused(api, client):
    logged_in(api, "alice")
    thread = api.create_thread("Private")
    other = ApiClient(http=client)
    logged_in(other, "bob")
    with pytest.raises(ApiError) as error:
        list(other.stream_chat(thread["id"], "hello"))
    assert error.value.status == 404


def test_unreachable_server_gives_a_friendly_error():
    unreachable = ApiClient("http://127.0.0.1:9")
    with pytest.raises(ApiError) as error:
        unreachable.login("alice", "whatever1")
    assert error.value.status == 0
    assert "Cannot reach the server" in error.value.detail
