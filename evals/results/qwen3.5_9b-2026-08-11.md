# Job match eval

- date: `2026-08-11`
- model: `qwen3.5:9b`
- prompt_version: `job_match@1`
- goldens: `evals/goldens/job_match.jsonl`
- cases_run: `25`
- scored_cases: `22`
- MAE: `6.77`
- refuse_accuracy: `3/3`
- target_MAE: `< 12`

| id | difficulty | expected | actual | abs_error | notes |
|---|---|---|---|---|---|
| jm_01 | easy | 92 | 90 | 2 | near-perfect overlap with JD stack |
| jm_02 | easy | 90 | 90 | 0 | strong frontend match |
| jm_03 | easy | 88 | 95 | 7 | core stack + Kafka fits well |
| jm_04 | easy | 91 | 95 | 4 | senior Go backend alignment |
| jm_05 | easy | 87 | 95 | 8 | analyst stack match |
| jm_06 | medium | 52 | 45 | 7 | backend overlap; missing K8s/Terraform |
| jm_07 | medium | 68 | 65 | 3 | core fits; Kafka gap lowers score |
| jm_08 | medium | 58 | 45 | 13 | React helps; TS/Next gaps |
| jm_09 | medium | 55 | 45 | 10 | backend half strong; frontend weak |
| jm_10 | medium | 78 | 90 | 12 | strong infra fit; K8s nice-to-have missing |
| jm_11 | medium | 34 | 20 | 14 | adjacent data skills, not ML eng |
| jm_12 | medium | 48 | 45 | 3 | Node helps; SQL/Postgres gap |
| jm_13 | hard | 12 | 15 | 3 | wrong specialty and seniority |
| jm_14 | hard | 8 | 0 | 8 | domain mismatch |
| jm_15 | hard | 26 | 20 | 6 | tech strength, role-type mismatch |
| jm_16 | hard | 10 | 0 | 10 | completely different specialty |
| jm_17 | hard | 5 | 0 | 5 | total mismatch |
| jm_18 | hard | 22 | 35 | 13 | Python helps slightly; quant gap dominates |
| jm_19 | medium | 62 | 65 | 3 | backend skills transfer; Python/FastAPI stack gap |
| jm_20 | easy | 93 | 95 | 2 | excellent platform match |
| jm_21 | medium | 74 | 85 | 11 | IC + light lead fit |
| jm_22 | hard | 40 | 35 | 5 | some ML signal; production gap |
| jm_23 | insufficient | null | REFUSED |  | JD too thin (<200 chars); expect JOB_DESCRIPTION_INSUFFICIENT |
| jm_24 | insufficient | null | REFUSED |  | empty description; expect refuse |
| jm_25 | insufficient | null | REFUSED |  | vague short JD under min chars |
