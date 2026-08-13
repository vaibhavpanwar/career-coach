# Resume skills eval

- date: `2026-08-11`
- platform: `openrouter`
- base_url: `https://openrouter.ai/api/v1`
- model: `qwen/qwen3.7-flash`
- prompt_version: `resume_extract@1`
- goldens: `evals/goldens/resume_skills.jsonl`
- cases_run: `10`
- ok_cases: `10`
- micro_precision: `0.982`
- micro_recall: `0.982`
- micro_f1: `0.982`
- p50_latency_ms: `19042`
- targets: precision ≥ 0.85, recall ≥ 0.90

| id | precision | recall | tp | fp | fn | missing | extra | notes |
|---|---|---|---|---|---|---|---|---|
| rs_01 | 1.00 | 1.00 | 7 | 0 | 0 | — | — | clear skills section + experience corroboration |
| rs_02 | 1.00 | 1.00 | 6 | 0 | 0 | — | — | frontend skills list |
| rs_03 | 1.00 | 1.00 | 8 | 0 | 0 | — | — | infra skills mixed into bullets |
| rs_04 | 1.00 | 1.00 | 6 | 0 | 0 | — | — | analyst tooling |
| rs_05 | 0.80 | 0.80 | 4 | 1 | 1 | rest | rest apis | skills only in experience bullets |
| rs_06 | 1.00 | 1.00 | 7 | 0 | 0 | — | — | js fullstack |
| rs_07 | 1.00 | 1.00 | 5 | 0 | 0 | — | — | ML stack; do not invent TensorFlow |
| rs_08 | 1.00 | 1.00 | 5 | 0 | 0 | — | — | junior; avoid soft-skill inflation |
| rs_09 | 1.00 | 1.00 | 5 | 0 | 0 | — | — | iOS native |
| rs_10 | 1.00 | 1.00 | 2 | 0 | 0 | — | — | anti-hallucination case; ignore inflated claims |
