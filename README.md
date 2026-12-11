# Agentic Project Management System

An agentic AI system that turns a client specification into a Scrum product
backlog and publishes it as tickets (GitHub Issues through MCP) after human approval.

> Status: Sprint 1 - skeleton (Docker Compose, Langfuse tracing, CI).

## Stack

| Layer | Choice |
|---|---|
| Orchestration | LangGraph + Deep Agents |
| LLM | Open-weight models: openai/gpt-oss-120b on Groq (dev), qwen3:4b on Ollama (local) |
| Data | PostgreSQL + pgvector, Redis |
| Observability | Langfuse v2 (self-hosted) |
| Runtime | Docker Compose, Python 3.12 |

## Prerequisites

- Docker Desktop (with Docker Compose)
- Git
- A Groq API key (free tier): https://console.groq.com

## Quick start

1. Copy the environment template and fill in your values (never commit `.env`):
cp .env.example .env


2. Start the infrastructure:

docker compose up -d

3. Open Langfuse at http://localhost:3000, create an account, a project, and an
   API key pair. Put the keys in `.env` (`LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`).

4. Build the application image and run the first traced call:
docker compose --profile app build app
docker compose --profile app run --rm app python -m agentic_pm.hello


A `ChatGroq` trace should appear in Langfuse under Tracing > Traces.

## Development

Run lint and tests in a container:
docker compose --profile app run --rm --no-deps -v "${PWD}:/app" app sh -c "pip install -q -r requirements-dev.txt && ruff check . && ruff format --check . && pytest -q"


CI runs the same checks on every pull request. The `main` branch is protected:
changes go through pull requests with a green CI.

## Project layout
src/agentic_pm/ application code (config, llm, tracing, agents, graph, rag, memory)
tests/ unit tests
docker/ Dockerfile and database init scripts
knowledge_base/ Scrum knowledge base (RAG)
eval/ evaluation specifications and reference backlogs
docs/ architecture, backlog and report material

