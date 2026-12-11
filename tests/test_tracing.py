from agentic_pm.config import get_settings
from agentic_pm.tracing import get_langfuse_handler


def test_langfuse_handler_can_be_built(monkeypatch):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-test")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-test")
    monkeypatch.setenv("LANGFUSE_HOST", "http://localhost:9")
    get_settings.cache_clear()
    try:
        handler = get_langfuse_handler(user_id="u", session_id="s", tags=["t"])
        from langfuse.callback import CallbackHandler

        assert isinstance(handler, CallbackHandler)
    finally:
        get_settings.cache_clear()
