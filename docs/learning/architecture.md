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

Mentor / Agent Layer

Responsible for

Tool calling over existing services

Career chat / Q&A

Orchestrating memory, jobs, resume, GitHub context

---

Retrieval Layer (optional, after mentor tools)

Responsible for

Chunking **existing** long text (resume, READMEs, saved JDs)

Embeddings + pgvector similarity

`retrieve_my_context` tool for the mentor agent

Not the primary path for structured facts (those stay SQL / career memory).

User “upload any PDF” Knowledge Base is a later add-on, not core.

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

Answers user questions via tool-calling agent.

Uses tools over

Career Memory

Profile

Current / saved Jobs

Resume

GitHub

Optional retrieval (embeddings) for long text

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

Mentor Agent Flow (preferred)

User Question

↓

LLM (tool calling)

↓

Tools (examples)

- get_career_memory
- get_profile
- get_resume_intelligence
- list_github_repos / readme
- search_jobs / list_saved_jobs / evaluate_job
- retrieve_my_context (optional, Phase 10)

↓

Tool results → final grounded answer

---

Optional retrieval (existing sources only)

Long text already in DB

↓

Chunking

↓

Embedding

↓

pgvector

↓

Mentor calls retrieve tool when needed

Supported auto-sources first

Resume text

GitHub READMEs

Saved job descriptions

User-uploaded notes / certificates — later, optional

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

Mentor agent (tool loop)

↓

Career Memory / Profile / Resume / GitHub / Jobs tools

↓

Optional: vector retrieve on long text

↓

Response (grounded in tool output)

---

Future Agent Architecture

Start as one mentor agent + tools (Phase 9).

Later split specialists if needed:

Resume Agent

Job Agent

Mentor Agent (orchestrator)

Learning Agent

Interview Agent

Every agent communicates through the backend.

Prefer tools/services — no agent directly owns raw SQL sprawl.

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