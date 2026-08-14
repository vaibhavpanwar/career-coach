# Architecture

How the career-coach backend is built today (as deployed).

---

## High level

```
React (Vercel)
      │ HTTPS + JWT
      ▼
FastAPI (api container)
      │
      ├── PostgreSQL  — source of truth
      ├── Redis       — ARQ job queue
      └── worker      — github_sync, resume_analyze, proof_profile_rebuild
      │
      └── External: Groq/OpenRouter (LLM), Cloudinary, GitHub OAuth, JSearch
```

Frontend is a thin client. Business logic lives in `app/services/`.

---

## Backend layout

```
app/
  api/routes/     HTTP routers (auth, resume, jobs, mentor, …)
  services/       Business logic
  models/         SQLAlchemy ORM
  schemas/        Pydantic request/response
  auth/           JWT helpers
  worker/         ARQ task definitions
  core/           config, errors, redis
  database/       engine, session, Base
alembic/          migrations
docker/           Dockerfile, compose, Caddyfile
evals/            offline LLM quality harness (not in prod path)
```

**Stack:** Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · ARQ · Postgres 16 · Redis 7

---

## API surface (routers)

| Prefix | Purpose |
|---|---|
| `/auth` | register, login, me |
| `/profile` | user profile CRUD |
| `/resume` | upload, analyze, intelligence |
| `/github` | OAuth connect |
| `/github/repos` | sync repos (→ background job) |
| `/career-memory` | LLM-facing career summary |
| `/proof-profile` | evidence reconciliation view |
| `/jobs` | search, save, evaluate, gap plan, bullets |
| `/mentor` | conversations, streaming chat, context attach |
| `/background-jobs` | poll async job status |
| `/health` | liveness |

---

## Database tables

ORM models in `app/models/`. Grouped by domain:

### Auth & profile

| Table | Model | Notes |
|---|---|---|
| `users` | `User` | email, password hash |
| `profiles` | `Profile` | name, target role, etc. |
| `resumes` | `Resume` | PDF metadata, parsed text, analysis JSON |

### GitHub evidence

| Table | Model | Notes |
|---|---|---|
| `github_connections` | `GithubConnection` | OAuth tokens |
| `github_repos` | `GithubRepo` | synced repos |
| `github_commits` | `GithubCommit` | commit metadata for skills |

### Skills

| Table | Model | Notes |
|---|---|---|
| `skills` | `Skill` | canonical skill catalog |
| `skill_aliases` | `SkillAlias` | normalize names → skill |
| `user_skills` | `UserSkill` | user ↔ skill claims |
| `repo_skills` | `RepoSkill` | skills inferred from repos |

### Jobs

| Table | Model | Notes |
|---|---|---|
| `user_jobs` | `UserJob` | saved/tracked jobs, status pipeline |
| `job_searches` | `JobSearch` | search session metadata |
| `job_artifacts` | `JobArtifact` | LLM outputs (bullets, gap plan, report) |

### Mentor & memory

| Table | Model | Notes |
|---|---|---|
| `career_memories` | `CareerMemory` | condensed career context for LLM |
| `mentor_conversations` | `MentorConversation` | chat threads |
| `mentor_messages` | `MentorMessage` | messages + tool calls |

### Ops & cost

| Table | Model | Notes |
|---|---|---|
| `background_jobs` | `BackgroundJob` | ARQ job status (github_sync, …) |
| `llm_calls` | `LLMCall` | token/cost tracking |
| `llm_call_payloads` | `LLMCallPayload` | request/response blobs |

Relationships: almost everything `user_id` → `users.id` with `ON DELETE CASCADE`.

---

## Background jobs (ARQ)

Worker entry: `app.worker.worker.WorkerSettings`

| Task | Trigger | Work |
|---|---|---|
| `github_sync` | POST `/github/repos/sync` | Pull repos/commits |
| `resume_analyze` | POST `/resume/analyze` | LLM skill extraction |
| `proof_profile_rebuild` | internal / profile flows | Recompute proof profile |

Queue state in Redis; **status** in `background_jobs` table.

---

## Request flow example (mentor message)

```
POST /mentor/conversations/{id}/messages
  → route (mentor.py)
  → service: load context, budget check, call LLM (streaming)
  → persist MentorMessage + LLMCall
  → optional tool calls → read user data from DB
  → SSE stream to client
```

---

## Config

`app/core/config.py` — pydantic-settings from `.env` / `.env.local`.

Production safety: rejects default JWT, `DEBUG=true`, short secrets when `APP_ENV=production`.

---

## What we are **not** using (yet)

- pgvector / RAG retrieval
- Celery (using ARQ)
- Managed RDS / ElastiCache (Postgres + Redis in Compose)
- Kubernetes

---

## Related

- Product flows: [product.md](product.md)
- Deploy: [deployment.md](deployment.md)
- Deep old HLD: [learning/hld.md](learning/hld.md)
