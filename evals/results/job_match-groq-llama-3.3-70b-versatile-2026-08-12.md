# Job match eval

- date: `2026-08-12`
- platform: `groq`
- base_url: `https://api.groq.com/openai/v1`
- model: `llama-3.3-70b-versatile`
- prompt_version: `job_match@2`
- goldens: `evals/goldens/job_match.jsonl`
- cases_run: `5`
- scored_cases: `4`
- MAE: `8.50`
- refuse_accuracy: `1/1`
- target_MAE: `< 12`

| id | difficulty | expected | actual | abs_error | notes |
|---|---|---|---|---|---|
| jm_01 | easy | 92 | 90 | 2 | near-perfect overlap with JD stack |
| jm_06 | medium | 52 | 40 | 12 | backend overlap; missing K8s/Terraform |
| jm_11 | medium | 34 | 20 | 14 | adjacent data skills, not ML eng |
| jm_15 | hard | 26 | 20 | 6 | tech strength, role-type mismatch |
| jm_23 | insufficient | null | REFUSED |  | JD too thin (<200 chars); expect JOB_DESCRIPTION_INSUFFICIENT |
