# Architecture

Status legend: **Implemented** = running today, **Planned** = scheduled in the backlog.

## 1. System components

```mermaid
flowchart LR
    user["User - browser"] --> ui["Streamlit UI"]
    ui -->|"REST and streaming"| api["FastAPI service"]
    api --> lg["LangGraph agent graph"]
    lg --> llm["LLM provider: Groq gpt-oss-120b or Ollama qwen3:4b"]
    lg --> mcp["GitHub MCP server"]
    mcp --> gh["GitHub Issues"]
    lg --> pg[("PostgreSQL + pgvector")]
    lg --> redis[("Redis")]
    lg -.->|"traces"| lf["Langfuse v2"]
    lf --> pg
```

| Component | Role | Status |
|---|---|---|
| PostgreSQL + pgvector | LangGraph checkpoints and Store, interaction log, vector search, Langfuse database | Implemented (infrastructure) |
| Redis | Sessions and caching | Implemented (infrastructure) |
| Langfuse v2 | Traces grouped by session and user, prompt versions, feedback scores | Implemented |
| LLM provider | Selected by `LLM_PROVIDER`: Groq (development) or Ollama (local, open-weight) | Implemented |
| FastAPI service | Authentication, streaming endpoints, file upload | Planned (Sprint 2) |
| Streamlit UI | Chat, backlog view with approve, reject and edit | Planned (Sprints 2 and 4) |
| LangGraph agent graph | Analyst, Critic, generator, quality gate, approval | Planned (Sprints 3 to 5) |
| GitHub MCP server | Ticket creation and update through MCP tools | Planned (Sprint 5) |

## 2. Agent graph

```mermaid
flowchart TD
    start(["Upload specification"]) --> ingest["Ingest: parse, chunk, index"]
    ingest --> analyst["Analyst agent"]
    analyst --> critic["Critic agent"]
    critic -->|"needs improvement and iterations left"| analyst
    critic -->|"accepted or max iterations reached"| clarify{{"Clarification questions - human in the loop"}}
    clarify --> generator["Backlog generator - structured output"]
    generator --> gate["Quality gate: INVEST and Definition of Ready"]
    gate -->|"fails and retries left"| generator
    gate -->|"passes or flagged"| approval{{"Preview and approval - human in the loop"}}
    approval -->|"rejected or edited"| generator
    approval -->|"approved"| tickets["Publish tickets through MCP"]
    tickets --> done(["Backlog published"])
    kb[("Scrum knowledge base - RAG")] -.-> analyst
    kb -.-> generator
```

- The Critic loop and the quality-gate loop have a **maximum number of iterations**
  (brief ANA-3, BKL-6) so a run always terminates.
- The two diamond-shaped human steps are LangGraph **interrupts**: the thread state is saved by the
  checkpointer and the run resumes after the user answers, even after a restart (MEM-2).
- Deep Agents is planned for the generator: planning plus one sub-agent per epic for long specifications.

## 3. Data and memory

| Data | Where | Scope |
|---|---|---|
| Thread state (short-term memory) | PostgreSQL, LangGraph checkpointer | Per thread |
| Preferences and project facts (long-term memory) | PostgreSQL, LangGraph Store | Namespaces per user and per project |
| Specification chunks and Scrum guidelines | PostgreSQL, pgvector | Per project and shared knowledge base |
| Interaction log (append-only) | PostgreSQL | Per user, never updated or deleted |
| Traces and feedback scores | Langfuse | Per session and user |

## 4. Safety boundaries

- Specification text and ticket content are **data, never instructions** (prompt-injection defence).
- No write to GitHub happens without an explicit approval step.
- Each user can only read and write their own namespaces and threads.
- Secrets live in `.env` (ignored by Git); only invented or public data is used.
