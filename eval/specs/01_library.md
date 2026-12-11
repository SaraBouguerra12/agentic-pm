# Library Management System

## 1. Introduction

A city library wants a web application to manage its catalogue and book loans.
The users are librarians and library members.

## 2. Functional requirements

### 2.1 Catalogue

Librarians can add, edit and remove books. Each book has a title, an author and an ISBN.

### 2.2 Loans

Members can borrow up to 5 books at the same time. A loan lasts 21 days.
Librarians can register returns and see overdue loans.

### 2.3 Search

Members can search the catalogue by title or author.

## 3. Non-functional requirements

| ID | Requirement |
| --- | --- |
| NFR-1 | The system must be fast |
| NFR-2 | Member data must be protected |

## 4. Business rules

A member can have at most 3 loans at a time. Late returns are subject to a fine.

## 5. Out of scope

Payment of fines and a mobile application.
