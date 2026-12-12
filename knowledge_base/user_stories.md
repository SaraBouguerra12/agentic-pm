# User stories

## Purpose

A user story is a short description of a need, written from the point of view of someone who uses or benefits from the system. It is a promise of a conversation, not a complete specification: the details are clarified through acceptance criteria and discussion.

## Standard format

Write stories as: "As a <role>, I want <capability> so that <benefit>." The role must be a real user or stakeholder, never "the system". The benefit explains why the story matters. If nobody can state the benefit, the story may not be worth building.

## Epics, stories, tasks, enablers and spikes

An epic is a large body of work that cannot be finished in one sprint and is split into stories. A user story delivers visible value to a user and fits in one sprint. A sub-task is a technical step inside a story and has no value on its own. An enabler is technical work such as infrastructure, architecture or refactoring that makes future stories possible; justify it by naming the stories it unlocks. A spike is a time-boxed investigation that reduces uncertainty; its result is knowledge such as a decision or an estimate, not a shippable feature. State the question and the time box.

## Common mistakes

Technical tasks written as stories, for example "create the users table". A vague role such as "As a user" when several user types have different needs. A solution disguised as a need, for example "I want a dropdown" instead of describing the goal. A story that is too large, such as "manage the catalogue", which hides adding, editing, removing and searching. A missing benefit.

## Example

Weak: "As a user, I want a database of books." Better: "As a librarian, I want to add a book with its title, author and ISBN so that members can find it in the catalogue."
