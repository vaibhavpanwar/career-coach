# Evals

Product-specific LLM quality checks for Career Coach — **not** public leaderboards.

Goldens live in `goldens/`. Runners write dated reports to `results/{suite}-{platform}-{model}-YYYY-MM-DD.md` (header pins `platform`, `base_url`, `model`, `prompt_version`).

Evals cost tokens → **on demand only** (CI keeps unit tests; skip evals on every commit).

---

## Model choices (2026-08-11 bake-off)

| Role | Platform | Model |
|---|---|---|
| **Prod / demo** | Groq | `llama-3.3-70b-versatile` |
| **Fallback** | OpenRouter | `qwen/qwen3.7-flash` |
| **Dev** | Ollama | `qwen3.5:9b` |
| Not for demos | Gemini free | `gemini-3.5-flash` (~20 RPD cliff) |

Full evidence: [`results/bakeoff_comparison-2026-08-11.md`](results/bakeoff_comparison-2026-08-11.md).

### Groq full-suite snapshot (pinned model)

| Suite | Metric | Result | Target |
|---|---|---|---|
| Job match | MAE / refuse | **6.23** / 3/3 | &lt; 12 |
| Resume skills | P / R / F1 | 1.00 / 0.91 / **0.95** | ≥0.85 / ≥0.90 |
| Mentor tools | F1 | **0.91** | ≥ 0.80 |
| Skill aliases | accuracy | **1.00** (30/30) | ≥ 0.95 |

Also: Day 8 prompt bump `job_match@1`→`@2` re-ran cleanly (MAE flat, version pinned). Day 9: when facts are already attached, **attachments_only** beats tools-only (fewer tokens, lower latency) — see `results/mentor_context_modes-groq-…`.

---

## Suites

| Suite | Golden file | n | Runner | What it measures |
|---|---|---|---|---|
| Job match | `goldens/job_match.jsonl` | 25 | `run_job_match.py` | Match score MAE + thin-JD refuse |
| Resume skills | `goldens/resume_skills.jsonl` | 10 | `run_resume_skills.py` | Skill extract precision / recall |
| Skill aliases | `goldens/skill_aliases.jsonl` | 30 | `run_skill_aliases.py` | Alias → canonical (DB; no LLM) |
| Mentor tools | `goldens/mentor_tools.jsonl` | 15 | `run_mentor_tools.py` | First-round tool-set F1 |
| Context modes | (inline in runner) | 5×2 | `run_mentor_context_modes.py` | Attachments vs tools |

Goldens are synthetic (no PII). Thin job descriptions should **refuse**, not invent a confident score.

---

## How to run

Uses `OPENAI_BASE_URL` / `OPENAI_API_KEY` / `OPENAI_MODEL` from `.env.local`.

```bash
# Full suites (Groq recommended for prod pin checks)
PYTHONPATH=. uv run python evals/run_job_match.py
PYTHONPATH=. uv run python evals/run_resume_skills.py
PYTHONPATH=. uv run python evals/run_skill_aliases.py   # needs seeded DB
PYTHONPATH=. uv run python evals/run_mentor_tools.py

# Cheap smoke
PYTHONPATH=. uv run python evals/run_job_match.py --ids jm_01,jm_06,jm_11,jm_15,jm_23
PYTHONPATH=. uv run python evals/run_resume_skills.py --limit 3
PYTHONPATH=. uv run python evals/run_mentor_tools.py --limit 5

# Day 9 — attachments vs tools
PYTHONPATH=. uv run python evals/run_mentor_context_modes.py
```

Flags: `--ids`, `--limit`, `--no-write` work on the main runners.

---

## Habits

1. **Prompt bump ⇒ re-run affected suite** on the pinned model; keep before/after in `results/`.
2. **Provider switch** = change the three `OPENAI_*` env vars, same commands.
3. **Quota** counts as a bake-off signal (Gemini free 20 RPD failed mid-suite; Groq completed).
4. LinkedIn / demo day: don’t burn quota on full evals the same day.

---

## Conclusion

We measured quality on **our** goldens (job match, resume extract, mentor tools), not public benches. Across local, Groq, OpenRouter, and Gemini, **Groq `llama-3.3-70b-versatile`** cleared every metric bar on a **complete** full run, won the hard short job slice, and stayed reliable under free-tier traffic we’d expect for a small LinkedIn demo. **OpenRouter Qwen** is the backup (strong resume, occasional shared-pool 429). **Ollama** stays for free local iteration. **Gemini free** is fine for tiny probes but not for prod demos (hard ~20 req/day stop).

Ship with Groq pinned, OpenRouter as fallback, re-run evals when prompts change, and treat rate-limits as part of quality — not noise.
