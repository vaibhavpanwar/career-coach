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

## Plan note (revised track)

- **Revised Phase 5 Mentor v2** wrapped — stream, attachments, window/summary, busy lock, context meter
- Next = **Revised Phase 6**: ARQ + Redis background jobs (`github_sync`, proof profile rebuild)
- Old roadmap Phase 9 mentor MVP still stands as foundation; v2 is production-grade chat
- Phase X polish still parked in `docs/revised_plan.md` (seen vs saved, etc.)

---

## Revised plan — Phase 2 Proof Profile (what I learned)

- Proof Profile ≠ LLM: entity resolution (aliases, manifests, set logic) is the product
- Signal ladder by precision: manifest > language > topics > description > career attestation; README LLM last (Phase X)
- `repo_skills` = evidence at source; `user_skills` = resolved verdict for the UI
- Same skill, multiple packages/files → dedupe by `skill_id` before insert or UniqueViolation on flush
- Sync must **prune** stale `(repo, source)` rows or ghost proof stays forever
- Resume `intelligence.skills` = claims; work-ex bullets + project tech = `attested` (not fake `proven`)
- No personal GitHub is a real segment — career evidence keeps the product honest for seniors
- Ship the gate first; provenance/onboarding/README LLM/rate-limit = Phase X, not blockers

---

## Revised plan — Phase 5 Mentor v2 (what I learned)

- Attachments = **refs not content** (`{type, id}`); resolve via same `TOOL_HANDLERS` / helpers — no duplicate SQL path
- `@` UX: `GET /context-options?trigger=&q=` → pick → `context_refs` on message; max 3 + ~8k char budget
- Prompt conflicts matter: “prefer attached” vs “always list_github_repos” — version bump + priority rules
- Circular FK (`conversations.summarized_upto` ↔ `messages`) → ORM needs explicit `foreign_keys=`
- SSE: `StreamingResponse` + `event:/data:` lines; acquire `CONVERSATION_BUSY` **before** stream starts (429 not broken SSE)
- Soft lock: `busy_at` + TTL (row lock alone dies after `commit` mid-stream)
- Split layers: `helpers/mentor_chat.py` (LLM loop) vs `services/mentor.py` (persist / lock / window)
- History window: last N verbatim + rolling `summary` / `summarized_upto_message_id`; summarize before chat when stale
- Observability: turn totals (`tokens_*`, `cost`, `latency`, `finish_reason`) ≠ per-round `llm_calls` ledger
- Context meter: **last** round `prompt_tokens` vs `MODEL_CONTEXT_LIMITS` (sum of rounds = cost, last = window fill)
- Local reasoning models: empty `content` → fall back to `reasoning` / guard string
- Keep JSON `POST .../messages` + SSE stream both while frontend settles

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

## Weak points — SQLAlchemy & databases

Proof Profile / sync me jo bar-bar atke — deliberate practise:

- [ ] Session lifecycle: `flush` vs `commit` vs `rollback`; ek sync = ek transaction
- [ ] Pending identity map: `select` DB dekhta hai, unflushed `db.add` nahi → duplicate INSERT / UniqueViolation
- [ ] Upsert patterns: select-then-add vs `ON CONFLICT` / `postgresql.insert(...).on_conflict_do_update`
- [ ] `UniqueConstraint` design: kyun `(repo_id, skill_id, source)` not just `(repo_id, skill_id)`
- [ ] `delete()` / prune orphans jab source signal gayab ho
- [ ] `db.execute(select(A, B)).all()` vs `scalars()` — join unpack galat mat karna
- [ ] JSONB columns: mutate carefully; evidence lists rebuild pe overwrite
- [ ] Alembic: additive columns, indexes, FK `ON DELETE CASCADE`
- [ ] Seed / alias uniqueness: global unique alias = pehli skill jeeti, collisions seed me pakadna
- [ ] N+1 vs batched queries jab bahut repos pe `resolve_alias` chale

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
- [ ] Phase X items in `docs/revised_plan.md` (content_hash, onboarding resume, README LLM, rate-limit sync)

---

## Notes

- Phase complete hone pe is file me 2–4 bullets add karte rehna.
- Weak points pe tick tab laga jab chhota drill / notes khatam ho.
- Optimizations tab tick jab actually implement ho — pehle se mat banao.
