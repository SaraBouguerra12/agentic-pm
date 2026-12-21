import os
import uuid
from urllib.parse import quote

import psycopg
import pytest
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from test_analysis_graph import Recorder, config

from agentic_pm.graph.analysis_graph import build_analysis_graph

DATABASE_URL = os.environ.get("TEST_DATABASE_URL")


@pytest.fixture
def checkpoint_url():
    if not DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL is not set")
    schema = f"ckpt_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        conn.execute(f'CREATE SCHEMA "{schema}"')
    separator = "&" if "?" in DATABASE_URL else "?"
    yield f"{DATABASE_URL}{separator}options=" + quote(f"-c search_path={schema},public")
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        conn.execute(f'DROP SCHEMA "{schema}" CASCADE')


def test_a_paused_run_survives_closing_every_database_connection(checkpoint_url):
    with PostgresSaver.from_conn_string(checkpoint_url) as saver:
        saver.setup()
        graph = build_analysis_graph(Recorder().nodes(), saver)
        assert "__interrupt__" in graph.invoke({"thread_id": "t1"}, config())

    after = Recorder()  # a new process: new connection, new nodes
    with PostgresSaver.from_conn_string(checkpoint_url) as saver:
        graph = build_analysis_graph(after.nodes(), saver)
        assert graph.get_state(config()).next == ("clarify",)
        final = graph.invoke(Command(resume={"Q-1": "5 books"}), config())

    assert final["status"] == "complete"
    assert "analyst" not in after.calls
    assert after.integrated_with == {"Q-1": "5 books"}
