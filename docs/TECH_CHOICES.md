# Technical choices

Each choice records the context we measured, the decision, and its consequence.

| # | Decision | Why (measured context) | Consequence |
|---|---|---|---|
| 1 | Langfuse **v2** self-hosted, not v3 | Host has 7.7 GB RAM and Docker gets 3.7 GB. v3 needs ClickHouse, MinIO, Redis, a web and a worker container. v2 needs one container plus PostgreSQL; the whole infrastructure uses about 220 MB | The Python SDK must stay on 2.x (`langfuse<3`) |
| 2 | **langchain 1.x** with a small compatibility shim (`src/agentic_pm/compat.py`) | The Langfuse v2 handler imports legacy `langchain.*` modules removed in langchain 1.x. Pinning langchain 0.3 instead forced an obsolete Deep Agents release. The shim maps three imports to `langchain_core` | Tested in CI; to remove if Langfuse is upgraded |
| 3 | **Configurable LLM provider**: Groq `openai/gpt-oss-120b` for development, Ollama `qwen3:4b` for local runs | Local CPU inference measured at 9.87 tokens/s with no usable GPU, too slow for development. Groq retired the Llama models we first tried (HTTP 404), so the model must be a setting, not code | Provider and model are environment variables; the local path remains available to demonstrate open-weight operation |
| 4 | Application runs in **Docker (Python 3.12)** | A device policy on the development machine blocks the `python.exe` created by `uv` in a virtual environment. The container is also the reproducible runtime the brief requires | Lint and tests run in a container locally and in GitHub Actions |
| 5 | **Pinned dependencies** (`requirements.lock`, from `pip freeze` in the image) | Brief requires pinned versions | Regenerated whenever dependencies change |
| 6 | **GitHub Issues** as the ticketing target, through MCP | Free, no extra account, official MCP server available; Jira is optional in the brief | Field mapping limited to issue types, labels and projects |
| 7 | **FastAPI + Streamlit** for API and UI | Pure Python, supports streaming, file upload and an editable backlog table | Authentication is implemented in the FastAPI layer |
| 8 | **PR-only `main`** with required CI, without an external approval | The project is individual, so a second reviewer does not exist | Self-review checklist in the Definition of Done |
| 9 | Redis published on host port **6380** | Port 6379 was already in use on the development machine | Containers still talk to `redis:6379` internally |
