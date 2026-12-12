# Splitting stories and non-functional requirements

## Splitting patterns

Split by workflow step, delivering a thin path from start to end first. Split by operation, such as create, read, update and delete. Split by business rule or data variation, delivering the simplest case first. Split by user role. Split the happy path from error handling and edge cases. Split by interface or platform. When uncertainty is the problem, create a spike first. Each resulting story must still deliver value and respect INVEST.

## Non-functional requirements

Non-functional requirements describe qualities such as performance, security, privacy, availability, accessibility and usability. They must be measurable. "The system must be fast" is not testable; "95 percent of searches return in under two seconds with 100 concurrent users" is.

## Where to put them in the backlog

A requirement that applies to every story, such as protecting personal data, belongs in the Definition of Done or in a constraint. A requirement that concerns one feature becomes an acceptance criterion of that story. A requirement that needs new infrastructure, such as a monitoring setup, becomes an enabler story.

## Constraints, assumptions and scope

Record technical or legal constraints separately from features. Record every assumption made when the specification is silent, so it can be confirmed. Keep an explicit out-of-scope list so that excluded items do not return as hidden stories.
