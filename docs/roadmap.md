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

- Third Party APIs
- Background Sync

## Deliverables

Connect JSearch

Store Jobs

Update Jobs

---

# Phase 8 — Job Matching

## Learn

- Semantic Matching
- LLM Evaluation

## Deliverables

Job Match %

Missing Skills

Recommendations

---

# Phase 9 — RAG

## Learn

- Embeddings
- pgvector
- Chunking
- Retrieval

## Deliverables

Upload Documents

Ask Questions

Retrieve Context

---

# Phase 10 — AI Mentor

## Learn

- Context Building
- Prompt Templates

## Deliverables

Career Chat

Personalized Advice

Learning Recommendations

---

# Phase 11 — Background Workers

## Learn

- Redis
- Celery
- Scheduling

## Deliverables

Daily

GitHub Sync

Job Sync

Career Memory Update

---

# Phase 12 — Agents

## Learn

- Tool Calling
- Agent Architecture

## Deliverables

Resume Agent

Job Agent

Mentor Agent

Learning Agent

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

# Success Criteria

The project should demonstrate

✓ Python

✓ FastAPI

✓ PostgreSQL

✓ SQLAlchemy

✓ Docker

✓ OAuth

✓ AI

✓ RAG

✓ Agents

✓ Background Workers

✓ Clean Architecture

before moving to frontend.