import os
import uuid

import pytest
from fakes import HashEmbeddings, ScriptedLLM
from fastapi.testclient import TestClient

from agentic_pm.api.main import create_app
from agentic_pm.app_store import AppStore
from agentic_pm.config import Settings
from agentic_pm.kb_store import KnowledgeStore
from agentic_pm.rag_store import SpecStore

DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
SECRET = "test-secret-" + "x" * 40


@pytest.fixture
def client():
    """API client wired to an isolated schema, fake embeddings and a scripted model."""
    if not DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL is not set")
    schema = f"api_{uuid.uuid4().hex[:8]}"
    embeddings = HashEmbeddings(256)
    llm = ScriptedLLM()
    settings = Settings(
        _env_file=None, jwt_secret=SECRET, langfuse_public_key="", langfuse_secret_key=""
    )
    store = AppStore(DATABASE_URL, schema=schema)
    app = create_app(
        settings,
        store,
        spec_store=SpecStore(DATABASE_URL, embeddings, dim=256, schema=schema),
        kb_store=KnowledgeStore(DATABASE_URL, embeddings, dim=256, schema=schema),
        llm=llm,
    )
    with TestClient(app) as test_client:
        test_client.llm = llm
        yield test_client
    store.drop_schema()
