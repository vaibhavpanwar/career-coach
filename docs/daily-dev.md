# Daily development

Commands and workflows for local work. Run from the **repo root** unless noted.

Env loading: `app/core/config.py` prefers `.env.local`, else `.env`.

---

## Option A — Docker (matches production)

Full stack: API + worker + Postgres + Redis.

```bash
# First time / after pull
uv sync

# Start (use .env.local on laptop if you have one)
docker compose --env-file .env.local -f docker/compose.yml up --build
# or
docker compose --env-file .env -f docker/compose.yml up --build

# Detached
docker compose --env-file .env.local -f docker/compose.yml up -d --build

# Stop
docker compose -f docker/compose.yml down

# Logs
docker compose -f docker/compose.yml logs -f api worker

# Migrate
docker compose --env-file .env.local -f docker/compose.yml exec api alembic upgrade head
```

- API: http://127.0.0.1:8000/docs (only if you expose port 8000; prod compose does not)
- With the hardened compose file, `api` / `db` / `redis` are **not** published to the host. For local pgAdmin, use the override below or `docker compose exec`.

### Local DB port for pgAdmin / TablePlus

Create `docker/compose.override.yml` (gitignored is fine) to expose Postgres only on localhost:

```yaml
services:
  db:
    ports:
      - "127.0.0.1:5432:5432"
  api:
    ports:
      - "127.0.0.1:8000:8000"
```

Then:

```bash
docker compose --env-file .env.local -f docker/compose.yml up -d
```

**pgAdmin / TablePlus (local Docker DB)**

| Field | Value |
|---|---|
| Host | `127.0.0.1` |
| Port | `5432` |
| Database | `career_coach` (or `POSTGRES_DB` from env) |
| User | `postgres` (or `POSTGRES_USER`) |
| Password | value of `POSTGRES_PASSWORD` in your env file |

---

## Option B — Bare metal (4 terminals)

Classic local dev without Docker.

```bash
# 1) Redis
brew services start redis
# redis-cli ping  → PONG

# 2) Ollama (if using local LLM)
ollama serve
ollama pull qwen3.5:9b

# 3) API
uv run uvicorn app.main:app --reload

# 4) Worker
PYTHONPATH=. uv run arq app.worker.worker.WorkerSettings
```

Migrate when you pull new code:

```bash
uv run alembic upgrade head
```

---

## Connect to production (VPS) database

Postgres on the VPS is **not** exposed to the internet (by design). Use one of these:

### 1) psql on the server (simplest)

```bash
ssh root@YOUR_VPS_IP
cd ~/career-coach
docker compose --env-file .env --profile edge -f docker/compose.yml exec db \
  psql -U postgres -d career_coach
```

### 2) pgAdmin via SSH tunnel (read-only debugging)

On your Mac, forward a local port through SSH into the **db container** network:

```bash
ssh -N -L 15432:localhost:5432 root@YOUR_VPS_IP
```

This only works if Postgres is bound on the VPS host. If not, run a one-off forward on the server:

```bash
# On VPS — temporary, dev only
docker compose --env-file .env -f docker/compose.yml exec db \
  sh -c 'apk add --no-cache socat 2>/dev/null; socat TCP-LISTEN:5432,fork,reuseaddr TCP:127.0.0.1:5432' &
```

Prefer **exec psql** or a short-lived port on `127.0.0.1` only — never open `5432` in the public firewall.

**pgAdmin (tunnel to VPS)**

1. SSH tunnel: `ssh -N -L 15432:127.0.0.1:5432 root@YOUR_VPS_IP` (with db reachable on VPS localhost)
2. pgAdmin → Register server:
   - Host: `127.0.0.1`
   - Port: `15432`
   - Database / user / password: from server `~/career-coach/.env` (`POSTGRES_*`)

---

## Alembic

```bash
uv run alembic upgrade head
uv run alembic current
uv run alembic history
uv run alembic revision --autogenerate -m "description"   # review before apply
```

Inside Docker:

```bash
docker compose --env-file .env.local -f docker/compose.yml exec api alembic upgrade head
```

---

## Lint & tests

```bash
uv run ruff check app
uv run ruff format app
uv run ruff format --check app
```

Pre-push hook (after `uv run pre-commit install --hook-type pre-push`):

```bash
git push   # runs ruff on app/ first
```

---

## Git

```bash
git status
git diff
git add <files>
git commit -m "message"
git push origin main    # triggers CI + deploy on main
```

---

## Troubleshooting

| Symptom | Check |
|---|---|
| Jobs stay `queued` | Worker running? `docker compose logs worker` |
| `QUEUE_UNAVAILABLE` | Redis up? |
| LLM errors locally | Ollama running? `OPENAI_BASE_URL` / `OPENAI_MODEL` |
| Migration errors | `alembic current` then `upgrade head` |
| CORS on prod | `ALLOWED_ORIGINS` includes exact FE origin (no trailing path) |
| Docker credential error (Mac) | Start Docker Desktop; check `docker-credential-desktop` in PATH |

---

## Related

- Production deploy: [deployment.md](deployment.md)
- Older command dump: [learning/dev_commands.md](learning/dev_commands.md)
