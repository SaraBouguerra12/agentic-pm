# Sprint 2 review and retrospective

## Sprint goal

A user can log in, upload a specification into a private thread, and chat with it in a
streaming interface, on top of an indexed Scrum knowledge base.

## Delivered (36 of 36 story points)

| Story | Points | Result |
|---|---|---|
| E2-1 Upload a specification | 5 | Upload endpoint with size limit, extension and content checks |
| E2-2 Parse and preserve structure | 5 | DOCX, PDF and Markdown parsed to sections, tables kept |
| E2-3 Chunk and index by project | 5 | pgvector index per user and per project, re-upload replaces |
| E2-4 Scrum knowledge base | 8 | 7 original documents, 35 indexed sections |
| E2-5 Chat with persistent threads | 8 | Streaming chat, progress, sources, history, Streamlit UI |
| E2-6 Authentication and isolation | 5 | argon2 passwords, JWT, per-user threads (404 for others) |

Velocity: Sprint 1 = 13, Sprint 2 = 36 points. Reference velocity for planning: 36.

## Demo (sprint review)

1. Register and log in, create a thread.
2. Upload `eval/specs/01_library.md`.
3. Ask how many books a member can borrow: the assistant cites sections 2.2 and 4 and
   points out that they contradict each other (5 versus 3), then asks which one applies.
4. Open Langfuse: the `chat_reply` trace carries the user id and the thread as session.
5. Register a second user: they see none of the first user's threads.

## Quality evidence

- 90 automated tests, run in CI with a real PostgreSQL + pgvector service.
- Isolation between users tested at store level and API level.
- Security cases tested: path traversal in file names, oversized files, mislabelled files,
  forged and expired tokens, prompt-delimiter breakout.

## Retrospective

### What went well

- Writing tests against a real database caught real defects early: a mislabelled `.docx`
  was accepted and indexed as plain text.
- Pull requests with green CI on every change kept `main` always working.
- Measuring before choosing (memory, speed) avoided dead ends: Langfuse v2, bge-m3.

### What did not go well

- External services change: the first Groq models were retired and returned 404.
- The development machine restricts some executables (no winget, no curl, a blocked
  virtual environment), which cost time before moving everything into Docker.
- Formatting failures after generating files, repeated twice.
- A Langfuse SDK and langchain version conflict needed a compatibility shim.

### Actions for Sprint 3

| Action | Owner | When |
|---|---|---|
| Run the formatter right after creating files, before the checks | Sara | Every PR |
| Add a startup check that the configured LLM model answers | Sara | Sprint 3 |
| Add "run the feature end to end once with the real model" to the Definition of Done | Sara | Now |
| Keep login rate limiting as a documented limitation for now | Sara | Report |

## Known limitations

- No rate limiting on login attempts.
- Traces in Langfuse contain user questions; the instance is local and private.
- Answers depend on the retrieval quality of the embedding model; no evaluation yet.

## Replanning

Sprint 3: E3-1, E3-2, E3-3, E3-4, E3-5, E3-7 (34 points). E3-6 is largely delivered by the
Sprint 2 chat and will be verified, not rebuilt. E4-6 and E5-3 move to "if time allows".
