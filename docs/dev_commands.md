# Dev commands cheat sheet

Frequently used commands for this repo. Run from the project root unless noted.

Env: prefers `.env.local` if present, else `.env` (`app/core/config.py`).

---

## One-time / setup

```bash
# Install deps
uv sync

# Activate venv (optional; `uv run` works without it)
source .venv/bin/activate
```

---

## App (FastAPI)

```bash
# Dev server with reload
uvicorn app.main:app --reload

# Or via uv
uv run uvicorn app.main:app --reload

# Custom host/port
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- API docs (when debug/local): `http://127.0.0.1:8000/docs`

---

## Worker (ARQ + Redis)

Background jobs: `github_sync`, `proof_profile_rebuild`, `resume_analyze`.

```bash
# Start worker (required for sync / resume analyze jobs)
PYTHONPATH=. uv run arq app.worker.worker.WorkerSettings
```

Keep this running in a **separate terminal** while the API is up.

If you see `module 'app.worker' has no attribute 'WorkerSettings'`, you used the
wrong path — must be `app.worker.worker.WorkerSettings`.

---

## Ollama (local LLM)

App defaults (`app/core/config.py`):

- `OPENAI_BASE_URL=http://localhost:11434/v1`
- `OPENAI_API_KEY=ollama`
- `OPENAI_MODEL=qwen3.5:9b` (or whatever you set in `.env` / `.env.local`)

```bash
# Start Ollama (macOS app / service)
ollama serve
# Often already running in the background after install — check with:
curl -s http://localhost:11434/api/tags | head

# List local models
ollama list

# Pull / update a model
ollama pull qwen3.5:9b

# Run interactively (smoke test)
ollama run qwen3.5:9b

# Model info (context, thinking, params)
ollama show qwen3.5:9b

# Stop a running model from memory (frees VRAM/RAM)
ollama stop qwen3.5:9b

# Remove a model from disk
ollama rm qwen3.5:9b
```

OpenAI-compatible check (same style the app uses):

```bash
curl -s http://localhost:11434/v1/models
```

If mentor/resume LLM calls fail with connection errors → Ollama not up or
wrong `OPENAI_BASE_URL` / `OPENAI_MODEL`.

---

## Redis

Redis must be running locally (default `redis://localhost:6379`).

```bash
# Start Redis (macOS Homebrew)
brew services start redis
# or
redis-server

# CLI
redis-cli
redis-cli ping          # PONG
```

### Useful `redis-cli` commands (ARQ)

```bash
redis-cli keys '*'
redis-cli keys 'arq:*'

# Inspect a result blob (binary/pickle — often unreadable as text)
redis-cli get arq:result:<job-id>

# TTL on a key
redis-cli ttl arq:result:<job-id>

# Clear everything (dev only — wipes all keys)
redis-cli flushdb

# Monitor live commands
redis-cli monitor
```

ARQ defaults keep job results ~1 hour (`keep_result=3600`). App job **status**
lives in Postgres `background_jobs`, not Redis.

---

## Alembic (Postgres migrations)

```bash
# Apply all migrations
uv run alembic upgrade head

# Current revision
uv run alembic current

# History
uv run alembic history

# One step up / down
uv run alembic upgrade +1
uv run alembic downgrade -1

# Autogenerate a new migration (review the file before applying)
uv run alembic revision --autogenerate -m "short description"

# Empty revision (manual SQL)
uv run alembic revision -m "short description"

# Show SQL without applying
uv run alembic upgrade head --sql
```

DB URL comes from settings / env (`database_url`).

---

## Typical local day — 4 processes

```bash
# 1) Redis (if not already a service)
redis-server

# 2) Ollama (if not already running as a macOS service)
ollama serve
# first time / new machine:
# ollama pull qwen3.5:9b

# 3) API
uvicorn app.main:app --reload

# 4) Worker
PYTHONPATH=. uv run arq app.worker.worker.WorkerSettings
```

Migrate when you pull new code:

```bash
uv run alembic upgrade head
```

---

## uv / Python odds and ends

```bash
# Run a one-off script with project deps
PYTHONPATH=. uv run python path/to/script.py

# Add a dependency
uv add package-name

# Lock / sync after pull
uv sync
```

---

## Git (frequent)

```bash
git status
git diff
git log --oneline -10

git add <files>
git commit -m "message"
git push
```

---

## Quick troubleshooting

| Symptom | Check |
|---|---|
| Jobs stay `queued` | Worker running? Redis up? `redis-cli ping` |
| `QUEUE_UNAVAILABLE` | Redis down or wrong `REDIS_URL` |
| LLM / mentor connection errors | `ollama serve`? `curl localhost:11434/v1/models`? model pulled? |
| Wrong / missing model | `ollama list` then `ollama pull <name>`; match `OPENAI_MODEL` |
| Migration errors | `uv run alembic current` then `upgrade head` |
| Import errors in worker | Use `PYTHONPATH=.` and correct `WorkerSettings` path |
| API not reloading | Restart uvicorn; confirm you're editing the right tree |

---

## Related docs

- Feature build order: `docs/revised_plan.md`
- Eval + deploy learning: `docs/beyond_development_learning.md`
