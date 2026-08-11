# Beyond Development Learning

> Practical roadmap **after** feature work. Do this in order:
>
> 1. **Evals + model selection** (measure quality, pick LLMs with evidence)
> 2. **Deployment** (Hetzner + Docker Compose + GitHub Actions)
>
> Product intent: `revised_product.md`. Build order for features:
> `revised_plan.md`. This file is the **day-wise learning track** for what is
> still left outside day-to-day feature coding.
>
> Budget mindset: stay near **₹1000/mo** for hosting + paid LLM demo traffic.
> Skip free flaky LLM routes for anything you call “live”.

---

# How to use this doc

- Each day has **Do** and **Done when**. Do not skip “Done when”.
- Evals cost money/tokens — run on demand, not on every commit.
- Log results in a simple markdown table (date, model, metric, cost, notes).
- When stuck, prefer a smaller golden set that you fully understand over a
  huge set you never label carefully.

**Suggested calendar**

| Block | Days | Focus |
|---|---|---|
| A | Eval 1–8 | Harness, goldens, metrics, model bake-off |
| B | Eval 9–10 | Document decisions + wire into README/CI-on-demand |
| C | Deploy 1–10 | VPS → Compose → TLS → CI/CD → drills |

---

# Part A — Evals

## Why evals before deploy

Shipping without evals means you cannot answer:

- “Is Groq model X good enough for mentor?”
- “Did this prompt change make job match worse?”
- “Why did we pick this model over that one?”

Interviewers care about **measured tradeoffs**. A small eval table beats
opinions.

## What to build (target harness)

Folder: `evals/` (create as you go).

| Suite | Golden data | Metric targets |
|---|---|---|
| Job match | ~20–30 `(career_memory, job_description) → expected match_score` | MAE under ~12 |
| Resume skills | ~8–10 resumes → hand-labelled skill lists | recall ≥ 0.90, precision ≥ 0.85 |
| Skill aliases | casing / unicode / synonyms → canonical | accuracy ≥ 0.95 |
| Mentor tools | ~15 questions → expected tool set | tool-selection F1 ≥ 0.80 |

Runner prints a markdown results table. Bumping a prompt version requires a
re-run of affected suites.

Extra experiment (high signal):

- Mentor **attached context** vs **autonomous tools** — quality, tokens,
  latency. Record the winner with numbers.

---

## Learning section — How to choose an LLM (and when)

This is a skill, not a one-time shopping decision. Use evals to decide.

### 1. Separate jobs inside *this* product

Do not pick “one best model for everything” blindly. Map workloads:

| Workload | Needs | Examples in this app |
|---|---|---|
| **Streaming chat** | Low latency, decent prose, tool calling | Mentor SSE |
| **Structured extract** | Schema obedience, low hallucinated fields | Resume JSON, job evaluate |
| **Ranking assist** | Consistency > creativity | Match score / gap plan |
| **Local/dev** | Free, offline, iterative | Ollama (dev only) |

A fast chat model can be mediocre at strict JSON. A great JSON model can be
slow/expensive for streaming mentor UX.

### 2. Decision checklist (run before paying monthly)

For each candidate model, score **on your golden set**, not Twitter benches:

1. **Task fit** — Does it pass *your* eval suite above the target?
2. **Latency** — p50/p95 for mentor stream; time-to-first-token matters.
3. **Cost** — ₹ per 1M tokens × expected daily calls (use `llm_calls` if you
   have them).
4. **Reliability** — Error/empty rate over 20–50 real calls (free OpenRouter
   routes often fail here).
5. **Limits** — Context window, tool calling support, streaming support.
6. **Ops** — OpenAI-compatible API? (Your app already speaks this.)
7. **Failure mode** — Truncation, refusal, tool loops — note what breaks.

Pick the **cheapest model that clears the bar**, not the smartest that
barely improves metrics.

### 3. Practical shortlist for this project (~₹1000 budget)

| Role | Lean choice | Why |
|---|---|---|
| Prod mentor stream | **Groq** paid mid/large Llama/Qwen-class | Speed + reliability |
| Prod structured (evaluate / extract) | Same Groq model *if* evals pass; else slightly stronger paid pin | Consistency |
| Dev | Local Ollama | Free iteration |
| Avoid for live demos | OpenRouter “free” auto routes | High no-response rate |

OpenRouter is fine as a **paid pinned model** backup when Groq lacks a
specific model — not as a free lottery.

### 4. When to switch models (rules of thumb)

| Signal | Action |
|---|---|
| Eval MAE/F1 misses target on current model | Try one stronger model; re-run same goldens |
| Quality OK, stream feels laggy | Prefer Groq / faster tier before “smarter” |
| Cost blows daily budget | Downshift model; shrink prompts; keep eval gate |
| Truncated mentor answers with `finish_reason=stop` | Check output budget / thinking models; re-eval |
| JSON parse failures spike | Prefer model better at structured output; tighten schema |

### 5. Bake-off template (copy into your notes)

```text
Date:
Suite: job_match | resume_skills | mentor_tools
Model A:
Model B:
N examples:
Metric A:
Metric B:
p50 latency A/B:
Est. ₹ / 100 calls A/B:
Winner:
Why (one sentence):
```

Store winners in README under “Model choices”.

---

## Evals — day-by-day plan

### Eval Day 1 — Scope + folder

**Do**

- Create `evals/` with `README.md` describing suites and how to run
- Pick **minimum** golden sizes to start (e.g. 10 job match, 5 resumes,
  8 mentor questions) — expand later
- Decide where results go (`evals/results/YYYY-MM-DD.md`)

**Done when**

Empty harness structure exists and you know which 3 suites matter first.

---

### Eval Day 2 — Job match goldens

**Do**

- Hand-label 10 `(career_memory snapshot, job_description) → match_score`
- Include easy / medium / hard / insufficient-description cases
- Write scores you would defend in an interview (not random)

**Done when**

10 labelled pairs committed (no secrets/PII — anonymize).

---

### Eval Day 3 — Job match runner

**Do**

- Script: load goldens → call evaluate path (or isolated helper) → compute MAE
- Print markdown table: id, expected, actual, abs_error
- Pin `prompt_version` + model name in the output

**Done when**

One command produces a results table for job match on the current model.

---

### Eval Day 4 — Resume skill goldens + runner

**Do**

- 5–8 anonymized resumes (or synthetic) with hand-labelled skills
- Runner: precision / recall vs labels
- Note alias issues separately (do not hide them inside “model dumb”)

**Done when**

Precision/recall print for one model; you can explain misses.

---

### Eval Day 5 — Mentor tool-selection goldens

**Do**

- 8–15 user questions with **expected tools** (e.g. `list_user_jobs`,
  `get_career_memory`)
- Mock or record tool names selected (full answer quality optional today)
- Metric: F1 on tool set

**Done when**

Tool-selection table runs; weak questions are marked “ambiguous”.

---

### Eval Day 6 — Model bake-off #1 (chat / mentor)

**Do**

- Run mentor suite (and a few live stream latency samples) on:
  - current local Ollama model
  - one Groq paid candidate
- Fill the bake-off template (latency + reliability + rough cost)

**Done when**

Written winner for **mentor stream** with numbers.

---

### Eval Day 7 — Model bake-off #2 (structured)

**Do**

- Re-run job match + resume suites on 2 models (same goldens)
- Compare MAE / precision-recall vs cost
- Decide: one shared prod model vs split chat/extract models

**Done when**

Written winner(s) for **structured** workloads.

---

### Eval Day 8 — Prompt regression habit

**Do**

- Change one prompt slightly (or bump version) on purpose
- Re-run affected suite; confirm table shows delta
- Document rule: “prompt bump ⇒ eval re-run”

**Done when**

You have before/after tables proving the harness catches drift.

---

### Eval Day 9 — Optional context experiment

**Do**

- Same 5 mentor questions: attachments-only vs tools-only
- Record answer quality (1–5 rubric), tokens, latency

**Done when**

One paragraph in results: which mode wins when.

---

### Eval Day 10 — Package for humans

**Do**

- Collapse latest results into README-friendly summary table
- Add “Model choices” subsection (who won, why, date)
- Add `make eval-job-match` (or uv script) documented in `evals/README.md`
- Note: CI runs unit tests always; evals **on demand** (cost)

**Done when**

A stranger can run one eval suite and understand the latest scores.

---

# Part B — Deployment

## Target stack (~₹1000/mo)

| Piece | Choice |
|---|---|
| Host | Hetzner CX22 (or similar) |
| Runtime | Docker Compose: `api`, `worker`, `postgres`, `redis`, `caddy` |
| CI/CD | GitHub Actions → GHCR → SSH deploy |
| DNS / edge | Cloudflare free |
| LLM | Groq paid (from eval winners) |
| Frontend | Caddy static on same VPS, or later separate |

**Not now:** Kubernetes, ECS/EKS, managed RDS/ElastiCache.

**Later optional:** Same Compose on AWS EC2 for the resume keyword — after
Hetzner works.

---

## Deployment — day-by-day plan

### Deploy Day 1 — Mental model + inventory

**Do**

- List processes: FastAPI, ARQ worker, Postgres, Redis
- List env keys needed in prod (names only)
- Pick hostnames (`api…`, `app…`)
- Create Hetzner account; note CX22 region/pricing

**Done when**

One-page checklist: services + env key names + URLs.

---

### Deploy Day 2 — VPS bootstrap

**Do**

- Create Ubuntu LTS CX22; SSH keys only
- Non-root sudo user; harden SSH
- UFW: `22`, `80`, `443`
- Install Docker Engine + Compose plugin

**Done when**

`docker run hello-world` works over SSH as non-root.

---

### Deploy Day 3 — Dockerize backend locally

**Do**

- `Dockerfile` for API (worker reuses image, different CMD)
- `docker-compose.yml`: api, worker, db, redis
- Migrate + health + enqueue one background job

**Done when**

Laptop `docker compose up` runs stack without local Homebrew DB/Redis.

---

### Deploy Day 4 — Production compose + Caddy

**Do**

- Prod override: restart policies; DB/Redis not public
- Caddy → `api:8000`
- Prod env rules: `APP_ENV=production`, `DEBUG=false`, strong JWT,
  real `ALLOWED_ORIGINS`, Groq base URL + **eval-chosen** model
- Document migrate-on-deploy

**Done when**

Prod compose is ready to copy to the VPS.

---

### Deploy Day 5 — First manual deploy

**Do**

- Env file on server only (never git)
- `compose up -d` + migrations
- Smoke: register/login, mentor message, one ARQ job

**Done when**

API works on VPS; data survives `compose restart`.

---

### Deploy Day 6 — Domain + TLS + OAuth URLs

**Do**

- Cloudflare DNS → VPS
- HTTPS via Caddy (prefer Full TLS to origin)
- Update GitHub OAuth callback + frontend origin allowlist

**Done when**

HTTPS + OAuth login succeed on real domain.

---

### Deploy Day 7 — CI only (GitHub Actions)

**Do**

- PR/push: ruff, pytest, alembic against disposable Postgres
- No deploy yet

**Done when**

Broken PR fails; clean `main` is green.

---

### Deploy Day 8 — CD (GHCR + SSH)

**Do**

- Build/push images on `main`
- SSH deploy: pull → up -d → migrate
- Secrets via GitHub Environment

**Done when**

Merge to `main` updates production without hand-copying code.

---

### Deploy Day 9 — Drills

**Do**

- Read logs: `docker compose logs -f api worker`
- Kill worker mid-job; observe task behaviour
- Rollback to previous image tag
- Confirm LLM daily budget / rate limits in prod

**Done when**

You can diagnose and roll back in under ~15 minutes.

---

### Deploy Day 10 — Hardening + story

**Do**

- Rotate leaked keys
- README: live demo URL + short deploy blurb + eval model table
- Optional stretch: mirror Compose on tiny AWS EC2 (keyword only)

**Done when**

Public demo stable; you can narrate eval → model pick → deploy in interviews.

---

# Interview talking points (keep handy)

1. **Evals:** “We pin prompt versions and re-run goldens when prompts change.”
2. **Model choice:** “Chat vs structured workloads; cheapest model that clears
   MAE/F1 and latency bars — measured on Groq vs local.”
3. **Deploy:** “Self-managed Hetzner, Docker Compose, Actions → GHCR → SSH,
   Cloudflare DNS, secrets off-box.”

---

# Deliberately skipped (for later)

- Full LangSmith/PromptLayer platform (start with markdown tables)
- Kubernetes
- Multi-region HA
- Fine-tuning

---

# Progress checkbox

**Evals**

- [ ] Eval Day 1
- [ ] Eval Day 2
- [ ] Eval Day 3
- [ ] Eval Day 4
- [ ] Eval Day 5
- [ ] Eval Day 6 (mentor model bake-off)
- [ ] Eval Day 7 (structured bake-off)
- [ ] Eval Day 8
- [ ] Eval Day 9
- [ ] Eval Day 10

**Deploy**

- [ ] Deploy Day 1
- [ ] Deploy Day 2
- [ ] Deploy Day 3
- [ ] Deploy Day 4
- [ ] Deploy Day 5
- [ ] Deploy Day 6
- [ ] Deploy Day 7
- [ ] Deploy Day 8
- [ ] Deploy Day 9
- [ ] Deploy Day 10
