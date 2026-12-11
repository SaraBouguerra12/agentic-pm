from agentic_pm import compat

compat.install()

from langfuse.callback import CallbackHandler  # noqa: E402

from agentic_pm.config import get_settings  # noqa: E402


def get_langfuse_handler(
    user_id: str | None = None,
    session_id: str | None = None,
    tags: list[str] | None = None,
) -> CallbackHandler:
    """Create a Langfuse callback handler, grouped by user and session."""
    s = get_settings()
    return CallbackHandler(
        public_key=s.langfuse_public_key,
        secret_key=s.langfuse_secret_key,
        host=s.langfuse_host,
        user_id=user_id,
        session_id=session_id,
        tags=tags,
    )
