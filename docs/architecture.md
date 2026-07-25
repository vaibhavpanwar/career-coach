# Architecture

> AI Career Mentor System Design

---

# Philosophy

The architecture should prioritize

- Scalability
- Maintainability
- Learning
- Clean Architecture
- AI-first design

This project is intentionally backend-heavy.

Frontend is only a client.

The backend contains all business logic.

---

# High Level Architecture

                    React Frontend

                           │

                    FastAPI Backend

                           │

        ┌────────────────────────────────┐
        │                                │
        │        API Layer               │
        │                                │
        └────────────────────────────────┘

                           │

        ┌────────────────────────────────┐
        │                                │
        │      Business Layer            │
        │                                │
        └────────────────────────────────┘

                           │

 ┌─────────────┬───────────────┬──────────────┐
 │             │               │              │
 │ PostgreSQL  │  Redis        │  Vector DB   │
 │             │               │              │
 └─────────────┴───────────────┴──────────────┘

                           │

                   Background Workers

                           │

                  External Integrations

- GitHub API
- Gmail API
- JSearch API
- OpenAI / Gemini

---

# Backend Stack

Language

Python

Framework

FastAPI

Database

PostgreSQL

ORM

SQLAlchemy

Migration

Alembic

Caching

Redis

Background Jobs

Celery

Vector Database

pgvector

Authentication

JWT

File Storage

Local
Later S3

AI

OpenAI
Gemini
Open Source Models

Deployment

Docker

---

# Folder Structure

app/

    api/

    core/

    config/

    database/

    models/

    schemas/

    services/

    # repositories/   # optional later — not required by default

    ai/

    rag/

    workers/

    auth/

    integrations/

    utils/

    tests/

main.py

---

# Layered Architecture

API Layer

Only handles

- Requests
- Responses
- Validation

Never business logic.

---

Service Layer

Contains

Business Rules

Examples

Resume Service

GitHub Service

Job Service

Career Memory Service

Mentor Service

---

Repository Layer (optional)

Not required for FastAPI community-style apps.

Default: services use SQLAlchemy `Session` directly via `Depends(get_db)`.

Add repositories later only if:

- query logic becomes large/duplicated
- you want a harder boundary for tests
- you explicitly choose DDD-style layering

When used, repositories only talk to the database — no AI, no business rules, no HTTP.

---

AI Layer

Responsible for

Prompt Engineering

LLM Calls

Structured Outputs

Career Memory Updates

Resume Analysis

Job Matching

---

RAG Layer

Responsible for

Document Chunking

Embeddings

Similarity Search

Retrieval

Context Building

---

Worker Layer

Runs scheduled tasks.

Examples

Daily GitHub Sync

Daily Job Sync

Career Memory Refresh

Embedding Generation

---

Core Services

Authentication Service

Login

Registration

JWT

Password Reset

---

Resume Service

Upload Resume

Extract Text

Store Resume

Trigger AI Analysis

---

GitHub Service

OAuth

Repository Sync

Languages

README

Commits

Projects

---

Job Service

Fetch Jobs

Store Jobs

Rank Jobs

Update Jobs

---

Career Memory Service

Most important service.

Responsibilities

Maintain user profile.

Merge information.

Update memory.

Never overwrite blindly.

Always merge intelligently.

---

Mentor Service

Answers user questions.

Uses

Career Memory

RAG

Current Jobs

Resume

GitHub

---

AI Service

Centralized LLM wrapper.

Responsibilities

Prompt Templates

JSON Outputs

Retries

Token Usage

Model Selection

Evaluation

---

Database Design

Users

Stores

Authentication

---

Profiles

Stores

Experience

Salary

Location

Preferences

---

Resumes

Stores

Resume Files

Resume Metadata

Version History

---

Repositories

Stores

GitHub metadata.

Examples

Name

Language

Stars

Description

Created Date

Updated Date

---

Jobs

Stores

Fetched jobs.

Examples

Title

Company

Location

Salary

Skills

Description

URL

---

Career Memory

Stores

Structured AI memory.

Example

Skills

Strengths

Weaknesses

Goals

Interests

Recommended Roles

Growth Areas

---

Documents

Stores

Every uploaded document.

Examples

Resume

Certificates

Offer Letters

Notes

Performance Reviews

---

Chat History

Stores

Conversation history.

Not AI memory.

Only messages.

---

RAG Architecture

Document

↓

Parser

↓

Chunking

↓

Embedding

↓

Vector Database

↓

Retriever

↓

Context Builder

↓

LLM

Supported Documents

Resume

README

Certificates

Notes

Books

Job Descriptions

PDFs

---

Career Memory Architecture

Resume

+

GitHub

+

Preferences

+

Jobs

↓

LLM

↓

Structured JSON

↓

PostgreSQL

This is NOT RAG.

This is structured memory.

---

Background Workers

Every Day

Sync GitHub

Fetch Jobs

Generate Insights

Update Career Memory

Refresh Embeddings

Delete Expired Jobs

---

Caching Strategy

Redis stores

Sessions

Frequently Used Jobs

LLM Responses

Temporary AI Results

Rate Limits

---

Authentication Flow

Register

↓

Verify

↓

Login

↓

JWT

↓

Protected APIs

---

GitHub Sync Flow

OAuth

↓

Access Token

↓

Repositories

↓

Store Metadata

↓

README Extraction

↓

Embedding Generation

↓

Career Memory Update

---

Resume Flow

Upload

↓

Extract Text

↓

LLM Analysis

↓

Structured JSON

↓

Career Memory

↓

Embeddings

---

Job Matching Flow

Career Memory

+

Job Description

↓

AI

↓

Match Score

↓

Missing Skills

↓

Resume Suggestions

---

Mentor Chat Flow

User Question

↓

Retrieve Career Memory

↓

Retrieve Relevant Documents

↓

Retrieve Current Jobs

↓

Build Prompt

↓

LLM

↓

Response

---

Future Agent Architecture

Resume Agent

Responsible for resumes.

---

Job Agent

Responsible for jobs.

---

Mentor Agent

Responsible for conversations.

---

Learning Agent

Tracks skill progress.

---

Interview Agent

Conducts interviews.

---

Every agent communicates through the backend.

No agent directly accesses the database.

Everything goes through Services.

---

Design Principles

Business logic never inside routes.

Never call OpenAI directly from APIs.

Always use Services.

Keep prompts centralized.

Never duplicate prompts.

Services own business rules and (by default) DB access.

DB/query helpers never call LLMs.

Workers never expose APIs.

Keep AI stateless.

Career Memory stores long-term intelligence.

---

Scalability

Frontend can be replaced.

LLM provider can change.

Vector DB can change.

Database can scale independently.

Workers can scale independently.

Everything should remain loosely coupled.

---

Final Architecture Goal

The backend should behave like an operating system for a person's career.

Every service contributes one piece of intelligence.

Together they create a persistent AI mentor that continuously grows with the user.