# Job match eval

- date: `2026-08-11`
- platform: `openrouter`
- base_url: `https://openrouter.ai/api/v1`
- model: `qwen/qwen3.7-flash`
- prompt_version: `job_match@1`
- goldens: `evals/goldens/job_match.jsonl`
- cases_run: `25`
- scored_cases: `21`
- MAE: `6.33` (21/22 scored; `jm_09` missed)
- refuse_accuracy: `3/3`
- target_MAE: `< 12`
- quota_note: One mid-run 429 on `jm_09` — OpenRouter/Alibaba shared-pool upstream rate-limit (`insufficient_quota`, not a hard daily 20 like Gemini). Rest of suite recovered; treat shared-pool blips as reliability signal.

| id | difficulty | expected | actual | abs_error | notes |
|---|---|---|---|---|---|
| jm_01 | easy | 92 | 92 | 0 | near-perfect overlap with JD stack |
| jm_02 | easy | 90 | 88 | 2 | strong frontend match |
| jm_03 | easy | 88 | 95 | 7 | core stack + Kafka fits well |
| jm_04 | easy | 91 | 95 | 4 | senior Go backend alignment |
| jm_05 | easy | 87 | 92 | 5 | analyst stack match |
| jm_06 | medium | 52 | 25 | 27 | backend overlap; missing K8s/Terraform |
| jm_07 | medium | 68 | 65 | 3 | core fits; Kafka gap lowers score |
| jm_08 | medium | 58 | 50 | 8 | React helps; TS/Next gaps |
| jm_09 | medium | 55 | ERROR |  | InstructorRetryException: Error code: 429 - {'error': {'message': 'Provider returned error', 'code': 429, 'metadata': {'raw': 'qwen/qwen3.7-flash is temporarily rate-limited upstream. Please retry shortly, or add your own key to accumulate your rate limits: https://openrouter.ai/settings/integrations', 'provider_name': 'Alibaba', 'is_byok': False, 'provider_error_code': 'insufficient_quota', 'limit_source': 'upstream_provider_shared_pool', 'remedy_hint': 'Retry shortly, add your own provider key (https://openrouter.ai/settings/integrations), or route to another provider with provider routing: https://openrouter.ai/docs/features/provider-routing'}}, 'user_id': 'user_3GZwc4zjzYIb15BTmisuRfKBFaj'} |
| jm_10 | medium | 78 | 88 | 10 | strong infra fit; K8s nice-to-have missing |
| jm_11 | medium | 34 | 15 | 19 | adjacent data skills, not ML eng |
| jm_12 | medium | 48 | 45 | 3 | Node helps; SQL/Postgres gap |
| jm_13 | hard | 12 | 5 | 7 | wrong specialty and seniority |
| jm_14 | hard | 8 | 5 | 3 | domain mismatch |
| jm_15 | hard | 26 | 20 | 6 | tech strength, role-type mismatch |
| jm_16 | hard | 10 | 10 | 0 | completely different specialty |
| jm_17 | hard | 5 | 5 | 0 | total mismatch |
| jm_18 | hard | 22 | 20 | 2 | Python helps slightly; quant gap dominates |
| jm_19 | medium | 62 | 60 | 2 | backend skills transfer; Python/FastAPI stack gap |
| jm_20 | easy | 93 | 92 | 1 | excellent platform match |
| jm_21 | medium | 74 | 78 | 4 | IC + light lead fit |
| jm_22 | hard | 40 | 20 | 20 | some ML signal; production gap |
| jm_23 | insufficient | null | REFUSED |  | JD too thin (<200 chars); expect JOB_DESCRIPTION_INSUFFICIENT |
| jm_24 | insufficient | null | REFUSED |  | empty description; expect refuse |
| jm_25 | insufficient | null | REFUSED |  | vague short JD under min chars |
