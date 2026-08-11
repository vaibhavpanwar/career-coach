# Revised Plan

> Three weeks through Phase 7 on top of the existing POC, then **Phase 8 —
> deployment** as a focused self-managed hosting track. Product intent lives
> in `revised_product.md`. This document is the build order.

---

# Principles

**Keep the code pattern.** `routes → services → models`, Pydantic schemas,
Alembic migrations, sync SQLAlchemy sessions. No rewrite, no repository layer,
no framework swap. The upgrade is architectural, not stylistic.

**Do not skip fields.** The POC drops data it already receives — salary
range, posting date, raw provider payloads. Every phase below models what
the source actually gives us, not the minimum the current screen needs.
Adding a column later costs a migration; recovering data we never stored
costs a re-fetch that may not be possible.

**Every derived value records how it was derived.** Any row produced by an
LLM stores `model`, `prompt_version`, and an `input_fingerprint`. This is
what makes caching correct, evaluation possible, and regressions visible.

**Cover the unhappy path.** Each phase has an explicit error-cases section.
A case is not "handled" because it raises a 500 — it is handled when the API
returns a typed error the frontend can act on.

**Migrations are additive first.** Add nullable, backfill, enforce, then
drop. Never a destructive single-step migration on a table with data.

---

# Phase 0 — Conventions

Set once, applied by every phase after. Roughly half a day.

## Error envelope

Every error response uses one shape. Register global handlers in
`app/main.py` for `HTTPException`, `RequestValidationError`, and
`Exception`.

```json
{
  "error": {
    "code": "RESUME_NO_TEXT_LAYER",
    "message": "This PDF has no extractable text. It looks like a scan.",
    "details": {"pages": 2},
    "request_id": "01JX...",
    "retryable": false
  }
}
```

`code` is a stable enum the frontend switches on. `message` is user-safe —
never `str(e)`. Internal detail goes to logs, keyed by `request_id`.

## Request context

Middleware assigns a `request_id` (ULID) per request, binds it to a
`contextvar`, adds it to every log line and every error body.

## Prompt versioning

Prompts move to `app/prompts/` as module constants, each with a version:

```python
RESUME_EXTRACT_V = "resume_extract@3"
CAREER_MEMORY_V = "career_memory@2"
JOB_MATCH_V = "job_match@4"
MENTOR_SYSTEM_V = "mentor_system@2"
```

Bump the version whenever prompt text changes. The version is written to
every row the prompt produces.

## Config discipline

`app/core/config.py` gains validation that fails startup rather than
degrading silently:

- `jwt_secret_key` — reject the default value and anything under 32 bytes
  when `app_env != "development"`
- `allowed_origins: list[str]` — replaces the hardcoded localhost regex in
  `app/main.py`
- `debug` — must be `False` when `app_env == "production"`
- `encryption_key` — new, Fernet key for token encryption

---

# Phase 1 — Hardening and the observability spine

**Week 1, days 1-2.** Nothing user-visible. Everything after this phase
depends on it.

## Migrations

**`github_connections`** — stop storing OAuth tokens in plaintext.

```
add    access_token_encrypted  BYTEA  NULL
backfill from access_token via Fernet
alter  access_token_encrypted  NOT NULL
drop   access_token
add    token_scope             VARCHAR(255) NULL
add    connected_at            TIMESTAMPTZ  NOT NULL DEFAULT now()
add    last_synced_at          TIMESTAMPTZ  NULL
add    revoked_at              TIMESTAMPTZ  NULL
```

**`llm_calls`** — new table. One row per LLM request, across every feature.

```
id                BIGSERIAL PK
user_id           INT FK users(id) ON DELETE SET NULL, NULL
feature           VARCHAR(64)  NOT NULL   -- resume_analyze | career_memory |
                                          -- job_evaluate | mentor | bullets | gap_plan
provider          VARCHAR(64)  NOT NULL
model             VARCHAR(128) NOT NULL
prompt_version    VARCHAR(64)  NOT NULL
tokens_in         INT          NULL
tokens_out        INT          NULL
cost_usd          NUMERIC(10,6) NULL
latency_ms        INT          NOT NULL
status            VARCHAR(16)  NOT NULL   -- ok | error | timeout
error_type        VARCHAR(128) NULL
trace_id          VARCHAR(128) NULL
created_at        TIMESTAMPTZ  NOT NULL DEFAULT now()

index (user_id, created_at DESC)
index (feature, created_at DESC)
```

This one table powers cost caps, the admin view, and evaluation baselines.

**`profiles`** — fields the product now needs.

```
add  target_role            VARCHAR(255) NULL
add  country                VARCHAR(2)   NULL   -- replaces hardcoded "in"
add  timezone               VARCHAR(64)  NULL
add  inferred_from_resume   BOOLEAN NOT NULL DEFAULT false
add  updated_at             TIMESTAMPTZ NOT NULL DEFAULT now()
```

## Code

- `app/helpers/ai.py` — wrap `extract_structured` and the mentor client so
  every call writes an `llm_calls` row on both success and failure. This is
  the single choke point; do not scatter instrumentation.
- `app/helpers/crypto.py` — Fernet encrypt/decrypt for the GitHub token.
- `app/api/deps.py` — a `check_llm_budget` dependency: sums today's
  `cost_usd` for the user, raises `LLM_BUDGET_EXCEEDED` (429) past the cap.
  Applied to every LLM-backed route.
- Fixed-window rate limiting per user per route group. In-process for now;
  it moves to Redis in Phase 6.
- Remove the debug `print` in `app/services/user_job.py`.

## Error cases

| Case | Behaviour |
|---|---|
| GitHub token decryption fails | `GITHUB_TOKEN_INVALID`, prompt reconnect |
| GitHub returns 401 on a synced account | Set `revoked_at`, surface reconnect state |
| LLM provider timeout | `llm_calls` row with `status=timeout`, retry once, then `AI_UNAVAILABLE` (503, retryable) |
| LLM returns unparseable structure | One reprompt, then `AI_INVALID_OUTPUT`, never a partial write |
| Daily budget exceeded | 429 with the reset timestamp in `details` |

## Done when

Every LLM call in the codebase produces an `llm_calls` row; no plaintext
token remains in the database; a request with a bad payload returns the
error envelope, not a stack trace.

---

# Phase 2 — Proof Profile

**Week 1, days 3-7.** The differentiating feature. Largest phase.

The hard part is not AI, it is **entity resolution**. "React", "React.js",
"reactjs", and a repo full of `.jsx` files are the same skill. Getting this
right is deterministic work — normalization, aliasing, set logic — and
should not be handed to an LLM.

## Migrations

**`skills`** — canonical registry, global rather than per-user.

```
id             SERIAL PK
slug           VARCHAR(128) UNIQUE NOT NULL   -- "react", "postgresql"
canonical_name VARCHAR(128) NOT NULL          -- "React", "PostgreSQL"
category       VARCHAR(32)  NOT NULL          -- language | framework | tool |
                                              -- platform | concept | soft
created_at     TIMESTAMPTZ  NOT NULL DEFAULT now()
```

**`skill_aliases`**

```
id        SERIAL PK
skill_id  INT FK skills(id) ON DELETE CASCADE
alias     VARCHAR(128) NOT NULL
source    VARCHAR(16)  NOT NULL   -- seed | llm | manual
UNIQUE (alias)
index (skill_id)
```

Seed both tables from a checked-in YAML covering the top few hundred
engineering skills with their common aliases and manifest package names.
This is boring, high-leverage data — it is what makes resolution accurate.

**`repo_skills`** — evidence at its source, one row per signal.

```
id        BIGSERIAL PK
repo_id   INT FK github_repos(id) ON DELETE CASCADE
skill_id  INT FK skills(id) ON DELETE CASCADE
source    VARCHAR(16) NOT NULL   -- language | manifest | topics | description | readme
weight    NUMERIC(4,3) NOT NULL  -- confidence for this signal
detail    JSONB NULL             -- {"bytes": 91234} | {"package": "next@14"}
UNIQUE (repo_id, skill_id, source)
index (skill_id)
```

Keeping `source` in the key means one repo can prove a skill four different
ways, and the UI can explain exactly which.

**`user_skills`** — the resolved Proof Profile.

```
id                    BIGSERIAL PK
user_id               INT FK users(id) ON DELETE CASCADE
skill_id              INT FK skills(id) ON DELETE CASCADE
resume_claimed        BOOLEAN NOT NULL DEFAULT false
evidence_repo_count   INT     NOT NULL DEFAULT 0
evidence_code_bytes   BIGINT  NOT NULL DEFAULT 0
evidence_code_share   NUMERIC(5,4) NULL
last_used_at          TIMESTAMPTZ NULL
verdict               VARCHAR(16) NOT NULL  -- proven | hidden | unproven | weak | attested
confidence            NUMERIC(4,3) NOT NULL
evidence              JSONB NOT NULL DEFAULT '[]'
computed_at           TIMESTAMPTZ NOT NULL DEFAULT now()
UNIQUE (user_id, skill_id)
index (user_id, verdict)
```

`verdict` is derived but stored, because the product filters and sorts on it
constantly. `computed_at` plus an explicit rebuild trigger keeps it honest.

**`github_repos`** — signals the sync already could have captured.

```
add  is_fork          BOOLEAN NOT NULL DEFAULT false
add  manifests        JSONB   NULL   -- parsed dependency files
add  size_kb          INT     NULL
add  topics           JSONB   NULL
add  default_branch   VARCHAR(255) NULL
add  skills_extracted_at TIMESTAMPTZ NULL   -- used later by README LLM (Phase X)
```

Resume provenance columns (`content_hash`, model/prompt version, etc.) and
`POST /onboarding/resume` are **Phase X** — not required for the Proof Profile
gate.

## Skill extraction, in precision order

1. **Manifests — highest precision, no LLM.** During sync, fetch
   `package.json`, `pyproject.toml`, `requirements.txt`, `go.mod`,
   `pom.xml`, `Gemfile`, `composer.json`, `Cargo.toml`. Map dependency names
   to skills through `skill_aliases`. A `next` dependency is unambiguous
   proof of Next.js in a way a README sentence never is.
2. **Languages** — the existing `github_repos.languages` byte counts,
   mapped directly to language skills. Byte share becomes evidence weight.
3. **Topics and description** — cheap string matching against aliases
   (description uses a skip-list for short/noisy tokens).
4. **Resume work-ex / projects — career attestation.** Reuse saved
   `resume.intelligence`: skills list = claims; experience bullets + project
   technologies = evidence with sources `resume_experience` /
   `resume_project`. Not code-proof — verdict `attested`.
5. **README via LLM — Phase X.** Lowest weight, last resort. Deferred so
   launch does not depend on the noisiest/costliest signal.

During sync, prune stale `repo_skills` per `(repo, source)` so removed
deps/topics do not leave ghost proof. Forks contribute no evidence; wipe
any leftover fork `repo_skills`.

## Verdict rules

```
github evidence + resume_claimed                         -> proven
github evidence + NOT resume_claimed                     -> hidden
NO github + career evidence (work-ex / projects)         -> attested
resume_claimed + NO github + NO career                   -> unproven
evidence only very weak weight (future readme)           -> weak
```

Forked repos contribute no evidence. Private repos count toward evidence but
their names are never shown unless the user opts in (opt-in UI = Phase X).

## Endpoints

```
GET   /proof-profile                 -> skills with verdict + evidence
GET   /proof-profile/summary         -> snapshot counts (incl. attested)
POST  /proof-profile/rebuild         -> recompute (Phase 6 makes this async)
GET   /proof-profile/skills/{slug}   -> one skill, full evidence trail
```

`POST /onboarding/resume` is **Phase X**.

## Error cases (Phase 2 core)

| Case | Behaviour |
|---|---|
| Repo empty, or no README, no manifests | Contributes zero evidence, not an error |
| Manifest present but unparseable | Log and skip that source; other sources still apply |
| No GitHub connected | Claims + career attestation still work; `evidence_available` true if resume intelligence exists |
| Unique `(repo, skill, source)` on sync | Dedupe by `skill_id` before insert (pending session rows) |

PDF hash dedupe, scanned/encrypted PDF codes, GitHub rate-limit partial
persist, and unresolved-alias admin bucket → **Phase X**.

## Done when

A user with a resume and/or GitHub gets a Proof Profile where skills trace to
specific signals (manifest / language / topics / description / career),
verdicts include `proven` | `hidden` | `attested` | `unproven`, and snapshot
numbers are reproducible from the database without calling an LLM for rebuild.

---

# Phase X — Deferred polish (later)

Not on the critical path. Do when cost, onboarding friction, pipeline UX, or
coverage gaps show up in real use. Order inside this phase is flexible.

## Resume provenance and analyze dedupe

```
resumes.add  content_hash                 VARCHAR(64) NULL
resumes.add  intelligence_model           VARCHAR(128) NULL
resumes.add  intelligence_prompt_version  VARCHAR(64)  NULL
resumes.add  analyzed_at                  TIMESTAMPTZ  NULL
resumes.add  page_count                   INT          NULL
```

- Same `content_hash` on re-upload → skip LLM analyze entirely
- Store which model/prompt produced `intelligence` for re-runs when prompts change

## Resume / PDF error envelope

| Case | Behaviour |
|---|---|
| PDF has no text layer (scanned) | `RESUME_NO_TEXT_LAYER` + page count |
| PDF encrypted | `RESUME_ENCRYPTED` |
| Too large / not a real PDF | `RESUME_TOO_LARGE` / `RESUME_INVALID` (magic bytes) |

## Onboarding fast path

```
POST /onboarding/resume  -> upload + extract + analyze + infer profile
```

One multipart call for new users; keep individual `/resume`, `/resume/analyze`,
`/profile` endpoints for re-runs.

## README via LLM (lowest weight)

- Only for concepts with no manifest/language/topic signal
- One call per repo, cached behind `github_repos.skills_extracted_at`
- Source `readme`, weight below other signals; can feed `weak` verdict

## Sync robustness

- GitHub rate limit mid-sync → persist partial progress, return
  `GITHUB_RATE_LIMITED` with reset time; never half-write a repo row
- Private repo name display opt-in

## Registry feedback loop

- Alias not in seed → park in an `unresolved` bucket for admin / seed growth

## Seen vs saved jobs (pipeline)

Today search upserts every JSearch hit into `user_jobs` with `status=SAVED`,
so the list endpoint mixes **feed discoveries** with the user's real pipeline.
That was fine to ship ranking + Gap Report; it is wrong for product UX.

Split the concepts:

| Concept | Meaning |
|---|---|
| **Seen** | Returned by search, persisted for ranking / Gap Report / dedupe |
| **Saved** | User explicitly put the job in their pipeline |
| Later statuses | applied / interview / offer / … on saved jobs only |

Implementation options (pick one when doing this):

1. Search insert uses `NO_RESPONSE` or a new `SEEN` status; user promotes via
   `PUT /user-jobs/{id}?status=saved`
2. Keep status for pipeline only; add `is_saved` (or equivalent) boolean
3. Default `GET /user-jobs` to `?status=saved` (or `is_saved=true`) so the
   pipeline UI is not a dump of every search hit

Gap Report / evaluate may still run on a **seen** job (needs a `user_jobs.id`);
the pipeline screen should list **saved** jobs only.

## Done when

Re-analyze is cheap when the PDF is unchanged, onboarding is one call, README
gaps can be filled without polluting high-confidence proof, sync survives
rate limits cleanly, and the job list is a real pipeline — not every job the
feed has ever returned.

---

# Phase 3 — Jobs and deterministic ranking

**Week 2, days 1-3.**

## Migrations

**`user_jobs`** — stop discarding what JSearch already returns.

```
add  source                    VARCHAR(32) NOT NULL DEFAULT 'jsearch'
add  job_posted_at             TIMESTAMPTZ NULL
add  job_expires_at            TIMESTAMPTZ NULL
add  salary_min                INT NULL
add  salary_max                INT NULL
add  salary_currency           VARCHAR(8) NULL
add  salary_period             VARCHAR(16) NULL
add  required_skill_ids        JSONB NULL
add  overlap_score             NUMERIC(5,4) NULL   -- deterministic, no LLM
add  evaluation_model          VARCHAR(128) NULL
add  evaluation_prompt_version VARCHAR(64) NULL
add  raw_payload               JSONB NULL
add  first_seen_at             TIMESTAMPTZ NOT NULL DEFAULT now()
```

`raw_payload` matters: provider responses change, and being able to
re-derive fields later without re-querying a paid API is worth the storage.

**`job_searches`** — new, so searches are cacheable and debuggable.

```
id             BIGSERIAL PK
user_id        INT FK users(id) ON DELETE CASCADE
query          TEXT NOT NULL
country        VARCHAR(2) NOT NULL
params         JSONB NOT NULL
result_count   INT NOT NULL
provider_ms    INT NULL
created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
index (user_id, created_at DESC)
```

## Code

- Query construction reads `profiles.country` instead of the hardcoded
  `"in"`, and `profiles.target_role` instead of inferring role every time.
- Ranking uses `user_skills` set overlap weighted by `verdict` — proven
  skills count more than unproven ones. Pure SQL and Python, zero LLM.
- Results are deduplicated across searches by `external_job_id`.
- Search responses cached briefly per `(user_id, query, country)` to avoid
  burning the RapidAPI quota on repeat loads.

## Error cases

| Case | Behaviour |
|---|---|
| JSearch quota exhausted | `JOB_PROVIDER_QUOTA`, serve the last cached result set with an `is_stale` flag rather than an empty screen |
| Provider 5xx or timeout | Retry once with backoff, then `JOB_PROVIDER_UNAVAILABLE` |
| Zero results | Not an error — return an empty list with the query that was used, so the user can widen it |
| Job description empty or under 200 chars | Rankable, but flagged `insufficient_description`; Gap Report refuses to evaluate it rather than hallucinating |
| Profile has no target role | Fall back to resume-inferred role, and say so in the response |
| Saved job now expired | Keep the row, mark `job_expires_at` past, surface in the pipeline |

## Done when

The feed returns ranked jobs with strong/missing skills inline, with no LLM
call in the request path, and every field JSearch provides is persisted.

Search currently persists hits as `SAVED` for simplicity. Splitting **seen**
vs **saved** pipeline semantics is **Phase X**.

---

# Phase 4 — Gap Report

**Week 2, days 4-7.** Where the product becomes worth returning to.

## Migrations

**`job_artifacts`** — one table for every generated per-job output.

```
id                 BIGSERIAL PK
user_job_id        INT FK user_jobs(id) ON DELETE CASCADE
kind               VARCHAR(32) NOT NULL   -- resume_bullets | gap_plan | cover_note
content            JSONB NOT NULL
model              VARCHAR(128) NOT NULL
prompt_version     VARCHAR(64)  NOT NULL
input_fingerprint  VARCHAR(64)  NOT NULL
created_at         TIMESTAMPTZ  NOT NULL DEFAULT now()
UNIQUE (user_job_id, kind, input_fingerprint)
index (user_job_id, kind, created_at DESC)
```

`input_fingerprint` is `sha256(career_memory_updated_at + job_description_hash
+ prompt_version)`. Identical inputs return the cached artifact with no LLM
call; a prompt bump or a profile change invalidates it automatically. This is
the caching strategy and the eval strategy in one column.

## Endpoints

```
POST /user-jobs/{id}/evaluate      -> match score + per-skill breakdown
POST /user-jobs/{id}/bullets       -> tailored resume bullets
POST /user-jobs/{id}/gap-plan      -> time-boxed plan to close the gaps
GET  /user-jobs/{id}/report        -> everything above, cached, one payload
```

## "Closest work" mapping

For each missing skill, find the user's repos with the highest adjacency —
shared language, shared ecosystem, or an adjacent skill in the same category
— and return the best match with a rough effort estimate. This is a ranked
SQL query over `repo_skills`, not an LLM judgement. The LLM only writes the
sentence explaining it.

## Error cases

| Case | Behaviour |
|---|---|
| Job description too thin to evaluate | Refuse with `JOB_DESCRIPTION_INSUFFICIENT`; do not produce a confident score from nothing |
| Proof Profile not built yet | `PROFILE_NOT_READY` with a link to build it |
| LLM returns a score outside 0-100 or missing fields | Reprompt once, then fail — never persist a partial evaluation |
| Bullets reference a skill the user cannot prove | Post-generation validation against `user_skills`; regenerate rather than help the user lie |
| User edits their resume after generation | Fingerprint changes, cache invalidates, next open regenerates |

The bullets validation rule is worth stating plainly: the product must never
generate a claim the evidence does not support. That is the entire thesis,
and violating it here would undermine everything else.

## Done when

Opening a saved job returns score, per-skill breakdown, closest-work mapping,
bullets, and a plan — served from cache on a second open with zero LLM spend.

---

# Phase 5 — Mentor v2

**Week 3, days 1-3.**

## Migrations

**`mentor_messages`**

```
add  attachments     JSONB NULL   -- [{"type":"github_repo","id":42}]
add  model           VARCHAR(128) NULL
add  prompt_version  VARCHAR(64)  NULL
add  tokens_in       INT NULL
add  tokens_out      INT NULL
add  cost_usd        NUMERIC(10,6) NULL
add  latency_ms      INT NULL
add  finish_reason   VARCHAR(32) NULL   -- stop | tool_limit | error | cancelled
```

**`mentor_conversations`**

```
add  summary                    TEXT NULL
add  summarized_upto_message_id INT NULL
add  total_cost_usd             NUMERIC(10,6) NOT NULL DEFAULT 0
add  archived_at                TIMESTAMPTZ NULL
```

Attachments store **references, not content**. Content stays fresh and the
table stays small.

## Endpoints

```
GET  /mentor/context-options                          -> attachable entities
POST /mentor/conversations/{id}/messages              -> existing, now accepts context_refs
GET  /mentor/conversations/{id}/stream?message_id=    -> SSE token + tool events
```

## Context handling

- Resolution reuses `TOOL_HANDLERS` from `app/helpers/mentor_tools.py`
  directly — the same functions the LLM calls, invoked by us instead. No
  duplicate data access paths.
- Attached context is injected before the user turn, and the system prompt
  states it is authoritative and already fetched, so the agent does not spend
  a round re-fetching it.
- Per-message scope by default, matching familiar `@`-mention behaviour.
- Budget: at most 3 attachments, ~8000 characters total, truncated with an
  explicit marker.
- History windowing: last N turns verbatim, everything older replaced by
  `conversations.summary`, regenerated when the window slides.

## Error cases

| Case | Behaviour |
|---|---|
| Attachment references a deleted or unsynced repo | Drop it, tell the user in the response rather than failing the message |
| Attachment belongs to another user | 404, not 403 — do not confirm the row exists |
| Tool raises | Existing soft-fail JSON stays; the agent explains what to set up |
| `max_rounds` exhausted | Save with `finish_reason=tool_limit` and a useful message. Today it persists a canned string as if it were an answer. |
| Stream drops mid-response | Persist the partial with `finish_reason=error`; the client can resume the conversation without a phantom message |
| Two messages sent concurrently in one conversation | Row-level lock on the conversation; second request waits or returns `CONVERSATION_BUSY` |
| Budget exceeded mid-conversation | 429 before the call, never a half-charged turn |

## Done when

Chat streams tokens with visible tool status, attachments work end to end,
and every message row carries its own cost and latency.

---

# Phase 6 — Background jobs

**Week 3, days 4-5.**

Use **ARQ + Redis** rather than Celery. It is async-native, far smaller, and
fits a FastAPI codebase without dragging in a second concurrency model.

## Migration

**`background_tasks`**

```
id               UUID PK
user_id          INT FK users(id) ON DELETE CASCADE
kind             VARCHAR(64) NOT NULL   -- github_sync | proof_profile_rebuild
status           VARCHAR(16) NOT NULL   -- queued | running | succeeded | failed
progress_current INT NOT NULL DEFAULT 0
progress_total   INT NULL
result           JSONB NULL
error            JSONB NULL
attempts         INT NOT NULL DEFAULT 0
queued_at        TIMESTAMPTZ NOT NULL DEFAULT now()
started_at       TIMESTAMPTZ NULL
finished_at      TIMESTAMPTZ NULL
index (user_id, kind, queued_at DESC)
```

## Moved to background

- `POST /github/sync` — returns `202` with a task id. It currently blocks the
  request while looping every repo with several API calls each.
- `POST /proof-profile/rebuild`
- Follow-up nudge scan — a scheduled job over `user_jobs.applied_at`

`GET /tasks/{id}` returns status and progress for polling.

## Error cases

| Case | Behaviour |
|---|---|
| Worker dies mid-sync | Task stays `running` past a lease timeout, gets reaped and retried; repo upserts are idempotent on `(user_id, github_repo_id)` so a replay is safe |
| Duplicate sync requested while one is running | Return the existing task id rather than queueing a second |
| Redis unavailable | Health check reports degraded; sync returns `QUEUE_UNAVAILABLE` instead of silently doing nothing |
| Task fails repeatedly | Cap `attempts`, mark failed with a structured error the UI can display |

## Done when

Sync returns immediately with a task id, the UI shows real progress, and
killing the worker mid-run leaves no corrupt data.

---

# Phase 7 — Evals, tests, CI, README

**Week 3, days 6-7.** The phase that changes how the project is perceived.

## Eval harness

`evals/` with checked-in golden data:

- 30 `(career_memory, job_description) -> expected match_score` pairs, hand
  labelled
- 10 resumes with hand-labelled skill lists
- 15 mentor questions with the expected tool set

Metrics:

| Metric | Target |
|---|---|
| `match_score` mean absolute error | under 12 |
| Resume skill extraction recall | above 0.90 |
| Resume skill extraction precision | above 0.85 |
| Skill alias resolution accuracy | above 0.95 |
| Mentor tool-selection F1 | above 0.80 |

Runner writes a markdown results table. Prompt version bumps require a re-run.

The manual-context feature gives one extra experiment worth running: attached
context versus autonomous tool selection, compared on answer quality, tokens,
and latency. A measured tradeoff is worth more than an opinion.

## Tests

Not exhaustive — targeted at what actually breaks:

- Auth: registration, login, expired token, malformed token
- **Cross-user ownership on every scoped route** — user A must not read user
  B's job, conversation, repo, or profile. Table-driven across all routes.
- Skill resolution: aliases, casing, unicode, unknown terms
- Verdict computation: all four branches
- Error envelope: each documented error code returns its shape
- Mentor loop with a mocked LLM: tool round-trip, tool limit, tool error

## CI

GitHub Actions on push and pull request: `ruff check`, `ruff format --check`,
`pytest`, and `alembic upgrade head` against a throwaway Postgres to catch
broken migration chains. Evals run on demand, not per commit — they cost
money.

Add `ruff` and `pytest` to a dev dependency group; `ruff` is configured in
`pyproject.toml` today but is not actually installed.

## README

Currently empty, which is the single biggest gap in how this project is
perceived. It needs:

- The one-line thesis from `revised_product.md`
- A demo GIF of the Proof Profile screen
- A Mermaid architecture diagram
- The eval results table
- Stack, local setup, environment variables
- A live demo link

## Done when

CI is green on a fresh clone, the eval table is in the README, and a stranger
can understand the project in ninety seconds.

---

# Phase 8 — Deployment (self-managed)

**After Phase 7 (or in parallel once the app is demoable).** Goal: ship a
real public URL with professional ops habits — not Railway/Vercel plug-and-play.

**Target stack (budget ~₹1000/mo):**

| Piece | Choice |
|---|---|
| Host | Hetzner CX22 (or similar VPS) |
| Runtime | Docker Compose: `api`, `worker`, `postgres`, `redis`, `caddy` |
| CI/CD | GitHub Actions → build/push images (GHCR) → SSH deploy |
| DNS / edge | Cloudflare (free) |
| LLM | Groq paid, OpenAI-compatible base URL (swap from local Ollama) |
| Frontend | Same VPS via Caddy static, or separate FE deploy later |

**Out of scope for this phase:** Kubernetes, ECS/EKS, managed RDS/ElastiCache,
multi-region. Same Compose later lifts to AWS EC2 if you want the brand name.

**Learning outcome:** You can explain SSH hardening, reverse proxy + TLS,
secrets, migrations on deploy, zero-ish downtime restart, and a green CI
pipeline in an interview.

---

## Day-by-day plan

### Day 1 — Mental model + inventory

**Do**

- List every runtime process today: FastAPI, ARQ worker, Postgres, Redis
- List every secret/env the app needs (do **not** commit values): JWT,
  DB URL, Redis, Groq/OpenAI, GitHub OAuth, Cloudinary, JSearch, encryption
- Decide hostname (e.g. `api.yourdomain.com` / `app.yourdomain.com`)
- Create a Hetzner account; pick region; note CX22 specs

**Done when**

You have a one-page checklist of services + env keys + intended URLs.

---

### Day 2 — VPS bootstrap (no app yet)

**Do**

- Create CX22, Ubuntu LTS, SSH key only (disable password login)
- Create non-root sudo user; harden SSH
- Enable UFW: allow `22`, `80`, `443` only
- Install Docker Engine + Compose plugin
- Optional: `fail2ban`

**Done when**

You can `ssh` as non-root and `docker run hello-world` succeeds.

---

### Day 3 — Dockerize the backend locally

**Do**

- Add `Dockerfile` for the API (and reuse for worker with different CMD)
- Add `docker-compose.yml` for local parity: `api`, `worker`, `db`, `redis`
- Wire `DATABASE_URL` / `REDIS_URL` to compose services
- Confirm: migrate → API health → enqueue a background job → worker runs

**Done when**

`docker compose up` on your laptop runs the full backend stack without
local Homebrew Postgres/Redis.

---

### Day 4 — Production compose + Caddy

**Do**

- Add `docker-compose.prod.yml` (or override): restart policies, no published
  DB/Redis ports to the public internet
- Add Caddy (or Nginx) as reverse proxy → `api:8000`
- Document required prod env: `APP_ENV=production`, `DEBUG=false`, strong
  `JWT_SECRET_KEY`, real `ALLOWED_ORIGINS`, Groq base URL + model
- Alembic: document `upgrade head` as a deploy step (one-shot migrate
  container or entrypoint flag)

**Done when**

Compose file is ready to copy to the VPS; DB/Redis are internal-only.

---

### Day 5 — First manual deploy on Hetzner

**Do**

- Clone/pull repo on the VPS (or copy compose + use prebuilt images)
- Create `/etc/.../career-coach.env` on the server (never in git)
- `docker compose ... up -d`
- Run migrations
- Hit health endpoint via server IP / temporary host
- Smoke: register/login, one mentor message, one ARQ job

**Done when**

API answers on the VPS; worker consumes Redis jobs; data persists across
`compose restart`.

---

### Day 6 — Domain, TLS, Cloudflare

**Do**

- Point domain DNS (Cloudflare) A/AAAA → VPS
- Caddy automatic HTTPS (or Cloudflare Flexible/Full — prefer Full with
  origin certs)
- Update GitHub OAuth callback + `FRONTEND_ORIGIN` / `ALLOWED_ORIGINS`
- Update Cloudinary / any webhook URLs if needed

**Done when**

`https://api...` and FE origin work end-to-end with OAuth callback success.

---

### Day 7 — GitHub Actions CI (test only)

**Do**

- Workflow on PR/push: `ruff`, `pytest`, compose Postgres for migrations
- Cache deps; fail on format/lint
- No deploy yet — CI must be trustworthy first

**Done when**

A bad PR fails CI; a clean `main` is green.

---

### Day 8 — GHCR images + CD deploy

**Do**

- On `main`: build/push `api` (and worker) images to GHCR
- Deploy job: SSH to VPS → `docker compose pull` → `up -d` → migrate
- Use GitHub Environments + secrets: `SSH_KEY`, `HOST`, deploy env file
  path (or sealed secrets)
- Tag releases optionally (`v0.1.0`)

**Done when**

Merge to `main` updates production without hand-SSH for code changes.

---

### Day 9 — Observability + failure drills

**Do**

- Log strategy: `docker compose logs -f api worker`
- Disk/backup: Postgres volume backup script (cron dump to object storage
  or off-box later)
- Drill: kill worker mid-job; confirm task status / retry behaviour
- Drill: bad deploy rollback (`compose` previous image tag)
- Confirm `llm_daily_budget_usd` and rate limits behave in prod

**Done when**

You can diagnose a 5xx from logs and roll back in under 15 minutes.

---

### Day 10 — Hardening pass + resume write-up

**Do**

- Rotate any keys that ever leaked in chat/logs
- Confirm debug off, default JWT rejected in production config
- README: live demo URL, architecture blurb, deploy overview
- Optional stretch: same Compose on a small AWS EC2 for the “AWS” line
  (not required for Phase 8 done)

**Done when**

Public demo is stable; README links it; you can narrate the deploy path
in an interview without hand-waving.

---

## Error cases (deploy)

| Case | Behaviour |
|---|---|
| VPS reboot | Compose `restart: unless-stopped` brings stack back |
| Migrate fails mid-deploy | Deploy job fails; keep previous containers running |
| Redis down | Health degraded; enqueue returns typed `QUEUE_UNAVAILABLE` |
| Disk full (Docker logs) | Log rotation / size limits; alert via simple disk check |
| Secrets in git | Reject in review; rotate immediately |
| OAuth callback mismatch | Fix `ALLOWED_ORIGINS` + GitHub app URLs before debugging app code |

## Done when

- Public HTTPS URL serves API (and FE if co-hosted)
- `main` → CI → image → VPS is automatic
- Postgres data survives restarts; worker processes ARQ jobs
- Groq (or chosen paid LLM) works in prod with budget caps
- README has the live link and a short deploy section

## Cost guardrails

- Prefer one CX22 over managed DB/cache add-ons until traffic justifies them
- Pin one Groq model; avoid free OpenRouter routes for demos
- Watch Hetzner traffic + Docker image churn on GHCR
- Set billing alerts if you later mirror on AWS

---

# Sequencing

```mermaid
flowchart TD
    P0["Phase 0: Conventions"] --> P1["Phase 1: Hardening + llm_calls"]
    P1 --> P2["Phase 2: Proof Profile"]
    P2 --> P3["Phase 3: Jobs + ranking"]
    P3 --> P4["Phase 4: Gap Report"]
    P2 --> P5["Phase 5: Mentor v2"]
    P4 --> P6["Phase 6: Background jobs"]
    P5 --> P6
    P6 --> P7["Phase 7: Evals + CI + README"]
    P7 --> P8["Phase 8: Deploy Hetzner + Compose + GHA"]
    P2 -.-> PX["Phase X: Deferred polish"]
    P3 -.-> PX
```

Phase 2 is the gate. Jobs ranking, the Gap Report, and the mentor's context
all read from `user_skills`. If the Proof Profile is wrong, everything
downstream is confidently wrong.

Phase X is optional polish (Proof Profile: resume hash/onboarding, README LLM,
rate-limit sync, unresolved aliases; Jobs: seen vs saved pipeline). It can run
anytime after Phase 2/3 without blocking the critical path.

Phase 8 is the hosting track: Hetzner VPS, Docker Compose, Cloudflare, Groq,
and GitHub Actions CI/CD. It assumes a demoable app (Phases 2–6 largely in
place) and can start once local `compose` parity exists.

## Weekly checkpoints

| End of | Should be true |
|---|---|
| Week 1 | A user uploads a resume, connects GitHub, and sees a Proof Profile with traceable evidence |
| Week 2 | That user gets ranked jobs and a Gap Report with copyable bullets |
| Week 3 | Chat streams, sync runs in the background, CI is green, README is live |
| Phase 8 (~10 days) | Public HTTPS demo on Hetzner; `main` deploys via Actions; worker + DB healthy |

## If time runs out

Cut in this order: gap plan generation, follow-up nudges, then the admin cost
view. Do not cut evals or the README — they are what the three weeks are for.

---

# Deliberately deferred

Consistent with `revised_product.md`, these are not part of the three weeks
and are better learned as separate focused projects:

- **pgvector retrieval.** Only earns its place when a single attached
  document exceeds the context budget. Manual context selection plus the
  existing 4000-character README cap makes that case narrow today.
- **LangGraph.** The hand-written agent loop works. The genuine use case is a
  plan/draft/critique/revise resume-rewrite workflow with checkpointing —
  which is a clean standalone project.
- **Fine-tuning.** Nothing here needs a custom model.
