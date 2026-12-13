from pathlib import Path

import pytest
from api_client import ApiClient
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "ui" / "app.py")


@pytest.fixture
def app(client):
    """The Streamlit app wired to the real API through the test client."""
    at = AppTest.from_file(APP, default_timeout=30)
    at.session_state["client"] = ApiClient(http=client)
    at.run()
    return at


def press(at, label):
    next(b for b in at.button if b.label == label).click()
    return at.run()


def register(at, username="alice", password="correct horse battery"):
    at.text_input(key="register_username").input(username)
    at.text_input(key="register_password").input(password)
    return press(at, "Create account")


def test_login_page_is_shown_first(app):
    assert not app.exception
    assert app.title[0].value.endswith("Agentic Project Management")
    assert [t.label for t in app.tabs] == ["Log in", "Register"]


def test_registering_logs_the_user_in(app):
    register(app)
    assert not app.exception
    assert "alice" in app.sidebar.markdown[0].value


def test_wrong_password_shows_an_error(app):
    register(app)
    press(app, "Log out")
    app.text_input(key="login_username").input("alice")
    app.text_input(key="login_password").input("wrong password")
    press(app, "Log in")
    assert [e.value for e in app.error] == ["Incorrect username or password"]


def test_short_password_is_refused_with_a_message(app):
    register(app, password="short")
    assert app.error
    assert not app.sidebar.markdown


def test_create_a_thread_and_ask_a_question(app):
    register(app)
    app.sidebar.text_input(key="new_thread_title").input("Library project")
    press(app, "Create thread")
    assert app.header[0].value == "Library project"

    app.chat_input[0].set_value("how many books can a member borrow?").run()
    assert not app.exception
    texts = [m.value for chat in app.chat_message for m in chat.markdown]
    assert "how many books can a member borrow?" in texts
    assert any("five books" in text for text in texts)

    app.run()  # a fresh run loads the saved history from the server
    assert len(app.chat_message) == 2


def test_log_out_returns_to_the_login_page(app):
    register(app)
    press(app, "Log out")
    assert [t.label for t in app.tabs] == ["Log in", "Register"]
