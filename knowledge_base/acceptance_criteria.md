# Acceptance criteria

## Purpose

Acceptance criteria describe the conditions under which a story is accepted. They make the story testable and remove ambiguity. Each story should have at least two criteria, and at least one must cover an error case or an edge case, not only the happy path.

## Given, When, Then

The Gherkin style expresses a criterion as a scenario. Given is the starting context. When is the single action or event. Then is the observable outcome. And and But extend a step.

    Scenario: Member borrows an available book
      Given a member with 2 active loans
      And a book that has an available copy
      When the member borrows the book
      Then the loan is recorded
      And the due date is 21 days from today

## Negative and edge scenarios

A story is not complete without a failing case. Typical ones are invalid input, missing permission, a limit that is reached, an empty result and a duplicate.

    Scenario: Member exceeds the loan limit
      Given a member with 5 active loans
      When the member borrows another book
      Then the loan is refused
      And the member sees a message explaining the limit

## Writing rules

Describe one behaviour per scenario. Use business language and avoid interface details such as button names. State outcomes that can be observed, with concrete values rather than words like "quickly". Do not mix several actions in one When step. Use a scenario outline with an examples table when the same behaviour applies to several data values.

## Traceability

Every criterion should come from the specification. When the specification does not state a value, such as a loan limit, do not invent it: ask a clarification question and record the assumption until it is answered.
