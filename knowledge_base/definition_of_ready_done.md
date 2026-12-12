# Definition of Ready and Definition of Done

## Difference between the two

The Definition of Ready says when a story is clear enough to enter a sprint. The Definition of Done says when work is finished and releasable. Acceptance criteria belong to one story; the Definition of Done applies to every story.

## Definition of Ready checklist

A story is ready when it follows the "As a, I want, so that" format. It has at least two acceptance criteria, including one negative or edge case. It is small enough for one sprint. It has an estimate. Its dependencies are known and resolved or accepted. Its priority is set. Open questions are answered or explicitly recorded as assumptions.

## Definition of Done checklist

The code is reviewed and merged. Automated tests pass in continuous integration. All acceptance criteria are demonstrated. The feature works in a realistic environment, not only locally. Security and error handling were considered. Documentation is updated. No known defect is left unrecorded.

## How to use them

During backlog refinement, stories that fail the Definition of Ready are rewritten or sent back with a precise reason, for example "no negative scenario" or "estimate missing because the loan limit is unclear". During the sprint, a story that does not meet the Definition of Done is not counted as completed, even if the code exists.
