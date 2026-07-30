# Roadmap

> Learn Python by building a production-grade AI backend.

---

# Philosophy

The goal is NOT to finish the project quickly.

The goal is to become a strong Python Backend + AI Engineer.

Every phase introduces one new concept.

Do not skip phases.

Do not optimize early.

Do not use AI to generate entire features.

---

# Phase 0 — Foundation

## Goal

Set up the backend correctly and run it locally.

## Learn

- Python Project Structure
- FastAPI
- Virtual Environment (`uv`)
- Environment Variables
- Configuration
- Logging

## Deliverables

- FastAPI Running locally
- Health Check API
- Config + Logging wired

## Deferred

Docker is **not** part of Phase 0. Run everything locally until Phase 13 (Production).

---

# Phase 1 — Authentication

## Learn

- JWT
- Password Hashing
- Dependency Injection
- Authentication Flow

## Deliverables

- Register
- Login
- Protected Routes

---

# Phase 2 — Database

## Learn

- PostgreSQL
- SQLAlchemy
- Alembic
- Relationships
- Service layer (DB access in services; repository optional later)

## Deliverables

- User
- Profile
- Resume Tables

---

# Phase 3 — Resume Service

## Learn

- File Uploads
- PDF Parsing
- Validation

## Deliverables

Upload Resume

Extract Text

Store Resume

---

# Phase 4 — Resume Intelligence

## Learn

- Prompt Engineering
- Structured Outputs

## Deliverables

Extract

- Skills
- Experience
- Projects
- Education

Store in Database

---

# Phase 5 — GitHub Integration

## Learn

- OAuth
- REST APIs
- Pagination

## Deliverables

Connect GitHub

Sync

- Repositories
- Languages
- README
- Commits

---

# Phase 6 — Career Memory

## Learn

- AI Memory
- JSON Outputs
- Information Merging

## Deliverables

Generate

Career Memory

Examples

- Skills
- Goals
- Weaknesses
- Strengths

---

# Phase 7 — Job Service

## Learn

- Third Party APIs (JSearch / RapidAPI)
- Upsert / pipeline status (not Celery yet)

## Deliverables

- Connect JSearch (`/search-v2`)
- Smart search query from career memory + profile (role, location, experience ±2)
- Discovery live (no bulk DB store)
- `user_jobs` only on user action (save / evaluate)
- List / get / status update pipeline

## Note

Daily job sync stays Phase 11 (workers). Phase 7 is request-driven.

---

# Phase 8 — Job Matching

## Learn

- LLM evaluation (structured output)
- Cheap ranking vs expensive scoring

## Deliverables

- `POST /user-jobs/evaluate` — match %, missing skills, recommendations; save + cache
- Search: skill-overlap **rank** (no LLM score on every listing)
- Evaluation columns on `user_jobs`

## Note

Search does not auto-save 20 jobs. Evaluate = intentional save + deep LLM match.

---

# Phase 9 — AI Mentor (tools / agentic) ✅ DONE

> **Plan update:** Classic “upload PDFs → RAG” is **not** the hero of this phase.
> Career context already lives in resume, GitHub, career memory, and jobs.
> Mentor answers by **calling tools** over that data.

## Status

**Wrapped.** Tool-calling mentor + multi-conversation chat shipped.

## Learn

- Tool calling / function calling
- Agent loop (LLM → tool → LLM → answer)
- Context from existing services (not upload RAG)
- Conversation + message persistence (MVP, no cursor pagination)

## Deliverables (done)

- Mentor agent loop + tool registry
- Tools: career memory, profile, resume intelligence, saved jobs, GitHub connection/repos/readme
- Conversations: create/list/get + `POST .../messages` with history
- Personalized Q&A grounded in tool results

## Out of scope (deferred)

- User document-upload Knowledge Base UI
- pgvector / embeddings → **Phase 10**
- Celery / multi-agent split

---

# Phase 10 — Retrieval over existing sources (optional RAG tool)

## Learn

- Embeddings
- pgvector
- Chunking long text already in DB

## Deliverables

- Auto-chunk / embed: resume text, GitHub READMEs, saved job descriptions
- Mentor tool: `retrieve_my_context(query)` (similarity search)
- Optional later: user-uploaded notes / certificates (thin add-on)

## Note

This is **not** “replace tools with RAG”. Embeddings are one more tool when long prose must be searched. Structured facts stay on SQL / career memory tools.

---

# Phase 11 — Background Workers

## Learn

- Redis
- Celery
- Scheduling

## Deliverables

Daily

- GitHub Sync
- Job Sync (refresh discovery cache if needed)
- Career Memory Update
- Embedding refresh (if Phase 10 done)

---

# Phase 12 — Multi-agent polish

## Learn

- Agent architecture (specialists)
- Clear tool boundaries

## Deliverables

Specialize the Phase 9 mentor into optional agents:

- Resume Agent
- Job Agent
- Mentor Agent (orchestrator)
- Learning Agent

Phase 9 already introduces tool calling; this phase scales it.

---

# Phase 13 — Production

## Learn

- Docker
- Docker Compose
- Deployment
- Monitoring

## Deliverables

- Dockerfile + Compose
- Production Ready Backend

## Note

This is the first phase where we containerize. Until then, develop and run everything locally with `uv` + uvicorn.

---

# Product call flow (post Phase 8)

```text
Job listing (done)
  GET  /user-jobs/search     → JSearch + skill rank
  POST /user-jobs/evaluate   → LLM match + DB cache
  CRUD pipeline              → save / status

Career Q&A / guidance (Phase 9+)
  POST /mentor/chat
        ↓
  Agent + tools → memory, profile, resume, github, jobs
        ↓
  (+ Phase 10) retrieve_chunks for long text
        ↓
  Grounded answer
```

---

# Success Criteria

The project should demonstrate

✓ Python

✓ FastAPI

✓ PostgreSQL

✓ SQLAlchemy

✓ Docker

✓ OAuth

✓ AI (structured + mentor tools)

✓ Tool-calling agent (mentor)

✓ Optional retrieval / pgvector over **existing** sources (not upload-first RAG)

✓ Background Workers

✓ Clean Architecture

before moving to frontend.