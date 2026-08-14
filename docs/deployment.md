# Deployment

How the backend runs in production and how code gets there automatically.

---

## Live stack

```
Internet
  → DNS: career-coach-api.vaibhavpanwar.com → VPS IP
  → Caddy (HTTPS :443)
  → api container (uvicorn :8000)
  → worker (ARQ)
  → postgres + redis (internal Docker network only)
```

| Piece | Where |
|---|---|
| VPS | Hostinger KVM (Ubuntu) |
| Orchestration | Docker Compose (`docker/compose.yml`) |
| TLS | Caddy (`docker/Caddyfile`) |
| Frontend | Vercel (separate repo / project) |
| API URL | https://career-coach-api.vaibhavpanwar.com |

Compose on the server:

```bash
cd ~/career-coach
docker compose --env-file .env --profile edge -f docker/compose.yml up -d --build
```

`--profile edge` starts **caddy** in addition to api, worker, db, redis.

---

## Manual first-time setup (already done)

1. VPS: Ubuntu, Docker, UFW (`22`, `80`, `443`)
2. Clone repo to `~/career-coach`
3. Create `~/career-coach/.env` (never commit)
4. DNS `A` record: `career-coach-api` → VPS IP
5. `compose up` + `alembic upgrade head`
6. Verify https://career-coach-api.vaibhavpanwar.com/health

---

## CI/CD flow

File: `.github/workflows/ci.yml`

```
push to main
  ├── job: lint   (ruff check + format on app/)
  └── job: deploy (only if lint passed)
        SSH → VPS
        git fetch + reset --hard origin/main
        docker compose up -d --build
        alembic upgrade head
```

PRs run **lint only** — no deploy.

Local gate before push:

```bash
uv run pre-commit install --hook-type pre-push
```

---

## Secrets management

### On the VPS (application)

Single file: `~/career-coach/.env`

- Created manually on the server (copy structure from local, **not** the file itself)
- Git ignores `.env` / `.env.local`
- Compose reads it via `--env-file .env`
- `POSTGRES_PASSWORD`, `JWT_SECRET_KEY`, API keys, etc. live here

Required for production (`app/core/config.py` enforces when `APP_ENV=production`):

- `APP_ENV=production`
- `DEBUG=false`
- `JWT_SECRET_KEY` — strong, ≥32 bytes, not default
- `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`
- Cloudinary, GitHub OAuth, JSearch, encryption key, LLM keys
- `ALLOWED_ORIGINS` — JSON list with Vercel + custom domains
- `GITHUB_REDIRECT_URI` — `https://career-coach-api.vaibhavpanwar.com/github/callback`
- `FRONTEND_ORIGIN` — your Vercel / custom FE URL

Compose **overrides** `DATABASE_URL` and `REDIS_URL` to Docker service names (`db`, `redis`).

### On GitHub (deploy only)

Repo → Settings → Secrets and variables → Actions:

| Secret | Purpose |
|---|---|
| `VPS_HOST` | Server IP |
| `VPS_USER` | SSH user (e.g. `root`) |
| `VPS_SSH_KEY` | Private key for Actions → VPS (`vps_deploy`) |

**Not** stored in GitHub: app `.env` contents, DB password for pgAdmin, etc.

### SSH keys (two directions)

| Key | Where public | Where private | Purpose |
|---|---|---|---|
| Mac → VPS | VPS `authorized_keys` | Mac `~/.ssh/...` | You SSH in |
| GitHub Actions → VPS | VPS `authorized_keys` | GitHub `VPS_SSH_KEY` | CD deploy |
| VPS → GitHub | Repo Deploy keys or account SSH | VPS `~/.ssh/github_deploy` | `git pull` on server |

### Vercel (frontend)

Env vars in Vercel dashboard: API base URL pointing at `https://career-coach-api.vaibhavpanwar.com`.

---

## Deploy commands (manual fallback)

If Actions fails, SSH in:

```bash
cd ~/career-coach
git fetch origin main
git reset --hard origin/main
docker compose --env-file .env --profile edge -f docker/compose.yml up -d --build
docker compose --env-file .env --profile edge -f docker/compose.yml exec -T api alembic upgrade head
curl -fsS https://career-coach-api.vaibhavpanwar.com/health
```

---

## Demo seed (skills + 2 accounts)

One-time (or after `--reset`) on the VPS after deploy. **Rebuild the image** after seed scripts change (`script/` is baked into the image):

```bash
cd ~/career-coach
git pull   # or wait for CI deploy
docker compose --env-file .env --profile edge -f docker/compose.yml up -d --build

# 1. Skills catalog (~100 skills + aliases) — required for proof profile
docker compose --env-file .env --profile edge -f docker/compose.yml exec -T api \
  env PYTHONPATH=. uv run python script/seed_skills.py

# 2. Demo accounts: Shekhar Bhowmick + Swarnajit Kadam
docker compose --env-file .env --profile edge -f docker/compose.yml exec -T api \
  env PYTHONPATH=. uv run python script/seed_demo.py
```

`seed_demo.py` also runs `seed_skills` automatically unless you pass `--skip-skills`.

Re-create demo users from scratch:

```bash
docker compose --env-file .env --profile edge -f docker/compose.yml exec -T api \
  env PYTHONPATH=. uv run python script/seed_demo.py --reset
```

**Demo logins** (password `Demo@2026`, override with `DEMO_SEED_PASSWORD`):

| Name | Email |
|---|---|
| Shekhar Bhowmick | `shekhar.bhowmick@demo.career-coach.in` |
| Swarnajit Kadam | `swarnajit.kadam@demo.career-coach.in` |

Data lives in `data/demo/accounts.yaml` + `data/demo/resumes/*.txt`.

**During demo:** run proof profile rebuild live; search jobs via JSearch; create mentor chats yourself. **Do not click GitHub Sync** — connection is mocked.

Local (no Docker):

```bash
PYTHONPATH=. uv run python script/seed_skills.py
PYTHONPATH=. uv run python script/seed_demo.py
```

---

## What CI does **not** protect

- Logic bugs (only ruff today)
- Failed migrations after new containers start (migrate runs last)
- Automatic rollback

See [learning/beyond_development_learning.md](learning/beyond_development_learning.md) for hardening ideas.

---

## Related

- Local Docker: [daily-dev.md](daily-dev.md)
- Architecture: [architecture.md](architecture.md)
