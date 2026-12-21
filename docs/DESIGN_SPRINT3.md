# Sprint 3 design: analysis, critic loop and clarification

Status: designed and partly proven. The data model, the grounding check, the prompts and the
graph topology (including pause and resume on PostgreSQL) are implemented and tested without
any model. The model-backed nodes are built in the sprint, in the order of section 12.

## 1. Scope

| Story | Brief | Design |
|---|---|---|
| E3-1 Extract the project profile | ANA-1 | sections 3, 4, 6, 7 |
| E3-2 Detect ambiguities, contradictions, gaps | ANA-2 | sections 3, 6 |
| E3-3 Critic reflection loop | ANA-3 | sections 2, 5, 6 |
| E3-4 Clarification with the user | ANA-4 | sections 2, 8 |
| E3-5 Retrieve and cite guidelines | RAG-2 | sections 2, 10 |
| E3-7 Resume after a pause or restart | MEM-2 | section 9 |

## 2. Graph

```mermaid
flowchart TD
    start(["Start analysis"]) --> load["load_spec"]
    load --> guide["retrieve_guidelines"]
    guide --> analyst["analyst"]
    analyst --> grounding["grounding check - program"]
    grounding --> critic["critic"]
    critic -->|"revise and passes left"| analyst
    critic -->|"accepted, limit reached or review unavailable"| clarify{{"clarify - pause for the user"}}
    clarify --> integrate["integrate answers"]
    integrate --> finalize["finalize"]
    finalize --> done(["Profile complete"])
```

| Node | Kind | Role |
|---|---|---|
| load_spec | code | Reads the thread's chunks in document order; refuses an empty or too long document |
| retrieve_guidelines | code | Queries the Scrum knowledge base and records the sections used (RAG-2) |
| analyst | model | Produces or revises the `ProjectProfile` with structured output |
| grounding | code | Verifies every quote against the specification (no model involved) |
| critic | model | Produces a `Review` against the checklist |
| clarify | human | Pauses with `interrupt` when open questions exist; resumes with the answers |
| integrate | model | Applies the answers to the profile; skipped when nothing was answered |
| finalize | code | Marks the run complete |

Termination is guaranteed: the only cycle is critic to analyst, and it is cut by
`max_iterations` (default 3). The loop also ends when the Critic accepts or cannot produce a
valid review. The clarification step pauses once; there is no loop back from the user.

## 3. State

All values are plain JSON so that checkpoints are portable; Pydantic models are re-validated
from them. See `graph/state.py`.

| Key | Content |
|---|---|
| spec_chunks, guidelines | The specification and the guideline excerpts used |
| profile, grounding, review | Latest `ProjectProfile`, `GroundingReport`, `Review` as JSON |
| iteration, max_iterations | Analyst passes done and the hard limit |
| review_unavailable | The Critic failed after its retries; the run continues |
| answers | Question id to the user's text (blank answers are dropped) |
| status, errors | running, complete or failed, and readable messages |

## 4. Data model (`schemas/analysis.py`)

| Model | Purpose | Main rules |
|---|---|---|
| SourceRef | Section, heading and exact quote | Quote is checked by the grounding step |
| Goal, Persona, Constraint, OutOfScope | Profile items | At least one source each |
| Requirement | Functional or non-functional | Non-functional needs a category; functional has none |
| Assumption | Explicit guess when the specification is silent | Statement and basis |
| ClarificationQuestion | ambiguity, contradiction or gap | Contradiction cites two passages; ambiguity cites one; answered needs an answer |
| ProjectProfile | The whole analysis | At least one goal and one requirement |
| Finding, Review | The Critic's output | Checklist item must exist; the verdict is computed from severities |

Ids are optional in model output. `assign_ids` fills the missing ones deterministically
(G, P, FR, NFR, C, A, OOS, Q) and keeps existing ids, so ids are stable across revisions and
cannot collide. `integrity_problems` checks uniqueness, the FR or NFR prefix against the kind,
and that `related_ids` point to existing items. The verdict is never taken from the model:
a blocker or a major finding means revise, anything else means accept.

## 5. Grounding (`analysis/grounding.py`)

Each source quote is normalised (case, quotes, dashes, markdown, spaces) and searched in the
cited section, or in the whole document when no section is cited. An ellipsis splits a quote
into fragments that must appear in order. The report lists unverified quotes with the id of the
item that cites them and a reason (quote not in section, section does not exist). The Critic
receives this report, and the verified rate is an evaluation metric of its own.

## 6. Prompts (`analysis/prompts.py`)

Three prompts with versions `analyst-v1`, `critic-v1` and `integrator-v1`; the version is
attached to every Langfuse trace so that a learning-loop experiment can compare versions.

- The Analyst and the Critic share one checklist (`CHECKLIST`), so what is asked is what is checked.
- Specification, previous profile, findings and answers are wrapped in tagged blocks, closing
  tags inside the text are neutralised and attribute values are sanitised.
- Every system prompt states that these blocks are untrusted data and must never be obeyed.
- A revision pass adds the previous profile, the grounding report and the findings.
- A specification above 80,000 characters is refused in this sprint; longer documents are
  handled later by per-epic sub-agents.

## 7. Structured output and retries

The Analyst, the Critic and the integrator use structured output bound to the Pydantic
schemas. On a validation error the call is repeated at most twice, with the error message
added to the prompt. For the profile, `assign_ids` then `integrity_problems` run, and problems
are fed back the same way. After the retries the run fails with a readable message and no
partial profile is saved. The Critic is the exception: if it cannot produce a valid review,
the run continues with `review_unavailable` set, because a missing review must not block the
user.

## 8. API (new in the sprint)

| Endpoint | Behaviour |
|---|---|
| POST /threads/{id}/analysis | Starts the run, or returns the existing one unless `restart` is true. Streams events and ends on pause or completion |
| GET /threads/{id}/analysis | Status (none, running, awaiting_answers, complete, failed), profile, open questions, grounding rate, guidelines used |
| POST /threads/{id}/analysis/answers | Validates the answers, resumes the run and streams events |

Events (newline-delimited JSON): `status` (node and message), `grounding` (verified rate),
`review` (verdict and findings count), `paused` (the open questions), `complete` (the profile)
and `error`. Errors: 409 when no document is uploaded or when there is nothing to resume or
the question is already answered, 413 for a document above the limit, 422 for an unknown
question id, 404 for a thread that belongs to someone else.

## 9. Persistence and resume

The graph is compiled with the PostgreSQL checkpointer, using the application thread id as the
LangGraph thread id. This was checked on a real database: a run paused in one connection
resumed in a new one and recomputed nothing. The checkpoint is the source of truth for
`GET analysis`: awaiting answers means the graph has `clarify` as its next step.

One rule keeps resume correct: code that runs before `interrupt` in a node is executed again on
resume, so it must have no side effect. `clarify` only reads the state before it pauses.
A restart deletes the thread's checkpoints and starts again.

## 10. Observability

One Langfuse handler per run, with the user id and the thread id as session. Node names are
used as run names, and the prompt version and iteration are added as metadata. Retrieval is
traced with its queries and results.

## 11. Evaluation hooks

| Metric | How |
|---|---|
| Schema validity | Share of calls valid on the first try; retries counted |
| Grounding rate | Verified quotes divided by quotes, computed by the program |
| Defect recall | Seeded defects of `01_library.md` (one contradiction, one ambiguity, one gap) found |
| False questions | Questions raised on the clean specification `02_clean.md` (target zero) |
| Passes to accept | Analyst passes needed before the Critic accepts |
| Cost | Tokens and latency per run, from Langfuse |

## 12. Build order

1. Real nodes without the graph: load_spec, retrieve_guidelines, analyst with structured output and retries, on the library specification.
2. Critic node and the loop, with the grounding report.
3. Integrator node.
4. Service layer with the PostgreSQL checkpointer, then the three endpoints.
5. UI: analysis panel, questions form, guidelines used.
6. Evaluation on `01_library.md` and `02_clean.md`, then sprint review.

## 13. Decisions

| Decision | Reason | Alternative considered |
|---|---|---|
| Plain LangGraph for this graph | A fixed, bounded, testable flow with a human pause | Deep Agents: kept for backlog generation with one sub-agent per epic |
| Ids assigned by code | Stable and collision free | Ids written by the model |
| Verdict computed from severities | Cannot be argued away by the model | Model-provided verdict |
| Quotes verified by a program | Measures hallucination independently of any model | Asking the Critic to check quotes |
| Whole specification in context | Analysis needs the whole picture | Retrieval of top-k chunks, which misses contradictions |
| Maximum of 3 Analyst passes | Bounded cost and latency | Unbounded until accepted |
| Critic failure does not block | The user must not wait on a missing review | Fail the run |

## 14. Risks

| Risk | Mitigation |
|---|---|
| The model invents quotes | Grounding check, fed back to the Analyst and the Critic |
| The model returns invalid structures | Schema validation and two retries |
| The Critic always finds something | Hard limit and computed verdict |
| Questions about trivial points | Severity ranking, a clean-specification test, question-quality checklist item |
| A hostile specification | Untrusted-data rules, tag neutralisation, a flagging question, an injection case in the evaluation |
| Slow runs on a free quota | Three passes at most; measure tokens per run in the first week |
