# Key Learnings

> Phase 0–9 me kya seekha (short). Plan updates bhi yahan. Baad me practise ke weak points alag section me.

---

## Phase 0 — Foundation

- Project layout: `app/`, `uv`, venv
- FastAPI app + `/health`
- `pydantic-settings` se config / `.env`
- Basic logging setup

---

## Phase 1 — Auth

- Register / login flow
- Password hashing (argon2)
- JWT create + decode
- `Depends()` + `HTTPBearer` se protected routes

---

## Phase 2 — Database

- PostgreSQL + SQLAlchemy models (`Mapped`, `mapped_column`)
- Alembic migrations
- Relationships + `back_populates`
- Thin routes, logic in **services**

---

## Phase 3 — Resume Service

- File upload (`UploadFile`) + PDF-only validation
- PDF text extract (PyMuPDF)
- Cloudinary pe file store
- Resume row DB me (text + metadata)

---

## Phase 4 — Resume Intelligence

- Local LLM via Ollama + OpenAI-compatible client
- **Instructor** → Pydantic `response_model` (structured output)
- Prompt: extract only, don’t invent
- Thinking off: `reasoning_effort: none`
- Result JSONB me store + `force` se re-run / cache

---

## Phase 5 — GitHub

- OAuth: connect URL → callback → access token
- `state` JWT se user identify (callback pe Bearer nahi hota)
- GitHub REST + **pagination** (`page` / `per_page`)
- Repo sync upsert (`UniqueConstraint`)
- Languages + README (base64 decode) + commits
- Session: `flush` vs `commit` vs `rollback`
- FK `ondelete="CASCADE"` + ORM `cascade` / `delete-orphan`
- `with httpx.Client()` (context manager)
- Pydantic `from_attributes=True` for ORM → schema

---

## Phase 7 — Job Service

- JSearch `/search-v2` helper (`httpx` + Pydantic validate); discovery live, DB nahi
- Smart query: career memory role + profile location + experience ±2 years
- `user_jobs` pipeline: save on action only; `(user_id, external_job_id)` unique; status enum
- `HttpUrl` → DB: `model_dump(mode="json")`; param name shadowing (`status` vs FastAPI `status`)
- Duplicate save → 409; `APPLIED` pe `applied_at` set

---

## Phase 8 — Job Matching

- Evaluate = upsert job snapshot + LLM `JobMatchResult` (score, summary, missing_skills, recommendations)
- Cache: same `external_job_id` pe `evaluated_at` set ho to LLM skip (`force` se re-run)
- Search pe LLM score mat — skill-overlap se rank; deep score sirf Evaluate pe
- Pipeline clean: discovery results auto-save mat; compute waste vs clutter tradeoff samajhna

---

## Phase 9 — AI Mentor (tools / agentic) ✅

- Tool-calling agent ≠ RAG: LLM ↔ tools over **existing DB** (memory, profile, resume, jobs, GitHub)
- Registry: `TOOL_DEFINITIONS` (LLM menu) + `TOOL_HANDLERS` / `run_tool` (Python execute); soft-fail `{"error": ...}`
- Agent loop: `tools=` + `max_rounds` (tool cycles, HTTP retry nahi); final text jab `tool_calls` empty
- Multi-chat MVP: `mentor_conversations` + `mentor_messages`; history load → send message → persist user/assistant (tool turns DB me nahi)
- `model_validate` response ko schema fields tak filter karta hai; `flush` optional before commit
- Yeh **agentic tools** hai; **agentic RAG** tab jab Phase 10 me `retrieve_my_context` (embeddings) add ho

---

## Plan note (post Phase 9)

- Phase 9 wrapped — mentor chat + conversations + tools done
- Next = **Phase 10**: embed existing long text (resume / README / saved JDs) + retrieve tool
- Upload-first document vault still not core
- See `docs/roadmap.md` Phase 10+

---

## Weak points of Python (project ke baad practise)

Ye topics is project ke baad deliberately practise karunga:

- [ ] List comprehension
- [ ] `*args` and `**kwargs`
- [ ] Object vs dictionary
- [ ] Pydantic (deep dive — validators, nested models, `ConfigDict`)
- [ ] `with` / context managers (khud likhna)
- [ ] Async programming in Python (`async` / `await`, FastAPI async routes, `httpx.AsyncClient`)

---

## Later optimizations (jab real problem aaye)

Abhi skip — jab slow / rate-limit / scale dikhe tab karna:

- [ ] GitHub sync parallelize: `asyncio.gather` + `Semaphore` (HTTP parallel, DB writes serial)
- [ ] Sync me sirf top N repos enrich (languages / README / commits) — full list pe mat maarna
- [ ] OAuth `state` short-lived token (abhi login JWT expiry reuse)
- [ ] Resume analyze / GitHub sync background job pe (Phase 11 Celery)
- [ ] GitHub routes naming cleanup (`/github/sync`, `/github/repos` consistent)
- [ ] LinkedIn import (scraper nahi — paste/PDF pehle; alag thin phase)
- [ ] Consider salaries in job search query
- [ ] Mentor: truncate history by token budget; delete conversation endpoint


---

## Notes

- Phase complete hone pe is file me 2–4 bullets add karte rehna.
- Weak points pe tick tab laga jab chhota drill / notes khatam ho.
- Optimizations tab tick jab actually implement ho — pehle se mat banao.
