# Product Backlog

Single developer, six one-week sprints. Priorities are MoSCoW.
Requirement IDs refer to the project brief. SP = story points (Fibonacci).

Personas: **PO** (product owner who owns a client specification),
**Analyst** (business analyst who reviews the result), **Admin** (person who runs the system).

## Sprint plan

| Sprint | Goal | Milestone |
|---|---|---|
| 1 | Repo, CI, Docker Compose, first traced agent, architecture | Inception review |
| 2 | Ingestion, knowledge base, chat with threads, login | |
| 3 | Analyst, Critic reflection loop, clarification | Mid-term demo |
| 4 | Backlog generation (structured), estimation, backlog view | |
| 5 | Ticket publication via MCP with approval, memory, interaction store, feedback | |
| 6 | Evaluation, learning loop, report, demo video | Final defence |

## E1 - Foundations (Sprint 1)

| ID | Story | Brief | Prio | SP | Status |
|---|---|---|---|---|---|
| E1-1 | As an Admin, I want the whole infrastructure to start with `docker compose up` so that I can run it anywhere | Stack | Must | 5 | Done |
| E1-2 | As an Admin, I want CI on every pull request so that regressions are caught early | Quality | Must | 3 | Done |
| E1-3 | As an Analyst, I want every LLM call traced in Langfuse so that I can audit runs | OBS-1 | Must | 3 | Done |
| E1-4 | As an Admin, I want a documented architecture and DoD so that the project is understandable | Process | Must | 2 | Done |

## E2 - Ingestion and knowledge base (Sprint 2)

| ID | Story | Brief | Prio | SP | Status |
|---|---|---|---|---|---|
| E2-1 | As a PO, I want to upload a PDF, DOCX or Markdown specification so that the system can work on it | ING-1 | Must | 5 | Done |
| E2-2 | As a PO, I want the document parsed with its structure (headings, numbered sections, tables) so that nothing is lost | ING-2 | Must | 5 | Done |
| E2-3 | As a PO, I want the parsed document split by section and indexed per project so that retrieval can cite sections | ING-2 | Must | 5 | Done |
| E2-4 | As an Analyst, I want a Scrum knowledge base (user stories, INVEST, Gherkin, DoR/DoD, estimation) indexed in pgvector so that agents follow good practice | RAG-1 | Must | 8 | Done |
| E2-5 | As a PO, I want a web chat with streaming, file upload, progress display and persistent threads | UI-1 | Must | 8 | Done |
| E2-6 | As a user, I want to log in and have my own threads, isolated from other users | MEM-1 | Must | 5 | Done |

## E3 - Analysis and clarification (Sprint 3)

| ID | Story | Brief | Prio | SP | Status |
|---|---|---|---|---|---|
| E3-1 | As a PO, I want a project profile with identified requirements (goals, personas, FR, NFR, constraints, out of scope) | ANA-1 | Must | 8 | To do |
| E3-2 | As a PO, I want ambiguities, contradictions and gaps detected as clarification questions | ANA-2 | Must | 5 | To do |
| E3-3 | As an Analyst, I want a Critic agent to review the analysis against a checklist, with a maximum number of iterations | ANA-3 | Must | 8 | To do |
| E3-4 | As a PO, I want to answer the questions in the chat and see the answers used next | ANA-4 | Must | 5 | To do |
| E3-5 | As an Analyst, I want outputs to state which guidelines were retrieved | RAG-2 | Must | 3 | To do |
| E3-6 | As a PO, I want to ask questions about the specification and get answers citing sections | ANA-5 | Should | 5 | To do |
| E3-7 | As a user, I want a thread to resume after a restart or while waiting for me | MEM-2 | Must | 5 | To do |

## E4 - Backlog generation (Sprint 4)

| ID | Story | Brief | Prio | SP | Status |
|---|---|---|---|---|---|
| E4-1 | As a PO, I want epics, stories, sub-tasks, enablers and spikes generated | BKL-1 | Must | 8 | To do |
| E4-2 | As a PO, I want stories in the standard format with Given / When / Then criteria including a negative case | BKL-2 | Must | 5 | To do |
| E4-3 | As an Analyst, I want every item linked to its requirement and specification section | BKL-3 | Must | 5 | To do |
| E4-4 | As an Admin, I want output validated by a Pydantic schema with automatic retry | BKL-4 | Must | 5 | To do |
| E4-5 | As a PO, I want story points and MoSCoW priority with a short justification | BKL-5 | Should | 5 | To do |
| E4-6 | As an Analyst, I want stories checked against INVEST and the DoR, rewritten or flagged | BKL-6 | Should | 5 | To do |
| E4-7 | As a PO, I want a backlog view with approve, reject and edit actions | UI-2 | Must | 8 | To do |

## E5 - Publication, memory and learning (Sprint 5)

| ID | Story | Brief | Prio | SP | Status |
|---|---|---|---|---|---|
| E5-1 | As a PO, I want the approved backlog published as GitHub Issues through MCP | TKT-1 | Must | 8 | To do |
| E5-2 | As a PO, I want a preview and explicit approval before any ticket is created (LangGraph interrupt) | TKT-2 | Must | 5 | To do |
| E5-3 | As a PO, I want re-publishing to update existing tickets, not duplicate them | TKT-3 | Should | 5 | To do |
| E5-4 | As a user, I want my preferences and project facts remembered, isolated per user and project | MEM-3 | Must | 8 | To do |
| E5-5 | As an Admin, I want every interaction saved in an append-only store | LOG-1 | Must | 5 | To do |
| E5-6 | As a user, I want to give thumbs up/down with a comment on any output | LOG-2 | Must | 3 | To do |
| E5-7 | As an Admin, I want structured JSON logs sharing the Langfuse identifiers | OBS-2 | Must | 3 | To do |

## E6 - Evaluation and delivery (Sprint 6)

| ID | Story | Brief | Prio | SP | Status |
|---|---|---|---|---|---|
| E6-1 | As an Analyst, I want an evaluation of 5+ specifications with hand-written reference backlogs, including one prompt-injection case | Eval | Must | 8 | To do |
| E6-2 | As an Admin, I want a learning-loop experiment measured before and after | LOG-3 | Should | 8 | To do |
| E6-3 | As an Admin, I want token, latency and feedback metrics | OBS-3 | Should | 3 | To do |
| E6-4 | As a reader, I want a 15-25 page report and a 5-8 minute demo video | Deliverable | Must | 8 | To do |

## Icebox (Could / Won't for now)

ING-4 (Confluence import), BKL-8 (export), TKT-5 (second ticketing system), OBS-4 (dashboard),
MEM-4/5 (summarisation, memory view), RAG-3/4 (hybrid search, live re-indexing), UI-3 (thread list), BKL-7, TKT-4.
These are pulled in only if a sprint finishes early.

ING-3 (French or English specifications, configurable backlog language) was moved out of Sprint 2 to keep the sprint within capacity; planned for Sprint 3 if velocity allows.

E3-6 (ANA-5) is largely covered by the Sprint 2 chat and will be verified in Sprint 3. E4-6 and E5-3 are deferred to Sprint 6 if time allows. See docs/SPRINT_2.md for the velocity and the replanning.
