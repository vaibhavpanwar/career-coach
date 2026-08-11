# Evals

Hand-labelled goldens for measuring LLM quality on this product (not public leaderboards).

## Golden sizes (checked-in)

| Suite | File | Count | Metric target |
|---|---|---|---|
| Job match | `goldens/job_match.jsonl` | 25 | MAE under ~12 |
| Resume skills | `goldens/resume_skills.jsonl` | 10 | recall ≥ 0.90, precision ≥ 0.85 |
| Skill aliases | `goldens/skill_aliases.jsonl` | 30 | accuracy ≥ 0.95 |
| Mentor tools | `goldens/mentor_tools.jsonl` | 15 | tool-selection F1 ≥ 0.80 |

## Result path

`evals/results/{suite}-{model}-YYYY-MM-DD.md`

## How to run

Uses current `openai_model` / `openai_base_url` from `.env.local` (except skill aliases — DB only). Costs tokens — on demand only.

```bash
# Job match (MAE + refuse)
PYTHONPATH=. uv run python evals/run_job_match.py
PYTHONPATH=. uv run python evals/run_job_match.py --limit 3
PYTHONPATH=. uv run python evals/run_job_match.py --ids jm_01,jm_23

# Resume skills (precision / recall)
PYTHONPATH=. uv run python evals/run_resume_skills.py
PYTHONPATH=. uv run python evals/run_resume_skills.py --limit 2

# Skill aliases (deterministic; needs seeded DB)
PYTHONPATH=. uv run python evals/run_skill_aliases.py

# Mentor tool selection (first-round F1; tools not executed)
PYTHONPATH=. uv run python evals/run_mentor_tools.py
PYTHONPATH=. uv run python evals/run_mentor_tools.py --limit 5

# print only
PYTHONPATH=. uv run python evals/run_job_match.py --no-write
```

## Notes

- Goldens are synthetic / anonymized — no real PII.
- Job match rows with `expect_refuse: true` should hit thin-JD refusal, not a confident score.
- Skill alias expectations assume seeded aliases from `data/skills_seed.yaml`.
- Mentor suite scores non-ambiguous cases for micro-F1; ambiguous rows are listed but excluded from the headline F1.
- Prompt / model bumps require re-running affected suites.
- Bake-off later: same commands after switching provider in `.env.local` (Groq / OpenRouter / Gemini).
