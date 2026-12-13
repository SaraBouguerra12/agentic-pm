# Definition of Done

A story is **Done** only when all of the following are true.

## Code
- [ ] Code is typed, modular and reviewed through a pull request (self-review checklist).
- [ ] `ruff check`, `ruff format --check` and `pytest` pass in CI.
- [ ] New logic has unit tests; agent behaviour has at least one test on a fixed input.

## Behaviour
- [ ] All acceptance criteria (Given / When / Then) of the story are met and demonstrated.
- [ ] The feature works end to end through `docker compose up`, not only in isolation.
- [ ] The feature has been run once end to end with the real model, not only with test doubles.
- [ ] Structured outputs are validated by a Pydantic schema.

## Safety
- [ ] Content from documents and tickets is treated as data, never as instructions.
- [ ] No write to an external system happens without explicit human approval.
- [ ] No secret in Git; configuration through environment variables only.

## Observability
- [ ] Runs are traced in Langfuse with `user_id` and `session_id`.
- [ ] Structured logs carry the same identifiers, with no secrets or personal data.

## Documentation
- [ ] README or `docs/` updated when setup, architecture or behaviour changes.
- [ ] Pinned dependency versions updated (`requirements.lock`).

# Definition of Ready

A story is **Ready** for a sprint when it has: the "As a / I want / so that" format,
at least two Given / When / Then criteria (one negative case), a link to the brief
requirement it covers, an estimate in story points, and no unresolved dependency.

