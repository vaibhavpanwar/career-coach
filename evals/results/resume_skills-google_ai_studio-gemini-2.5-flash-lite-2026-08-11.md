# Resume skills eval

- date: `2026-08-11`
- platform: `google_ai_studio`
- base_url: `https://generativelanguage.googleapis.com/v1beta/openai`
- model: `gemini-2.5-flash-lite`
- prompt_version: `resume_extract@1`
- goldens: `evals/goldens/resume_skills.jsonl`
- cases_run: `3`
- ok_cases: `0`
- micro_precision: `1.000`
- micro_recall: `1.000`
- micro_f1: `1.000`
- p50_latency_ms: `278`
- targets: precision ≥ 0.85, recall ≥ 0.90

| id | precision | recall | tp | fp | fn | missing | extra | notes |
|---|---|---|---|---|---|---|---|---|
| rs_01 |  |  |  |  |  |  |  | InstructorRetryException: Error code: 404 - [{'error': {'code': 404, 'message': 'This model models/gemini-2.5-flash-lite is no longer available to new users. Please update your code to use a newer model for the latest features and improvements. We recommend you to use the Interactions API (https://ai.google.dev/gemini-api/docs/migrate-to-interactions).', 'status': 'NOT_FOUND'}}] |
| rs_02 |  |  |  |  |  |  |  | InstructorRetryException: Error code: 404 - [{'error': {'code': 404, 'message': 'This model models/gemini-2.5-flash-lite is no longer available to new users. Please update your code to use a newer model for the latest features and improvements. We recommend you to use the Interactions API (https://ai.google.dev/gemini-api/docs/migrate-to-interactions).', 'status': 'NOT_FOUND'}}] |
| rs_03 |  |  |  |  |  |  |  | InstructorRetryException: Error code: 404 - [{'error': {'code': 404, 'message': 'This model models/gemini-2.5-flash-lite is no longer available to new users. Please update your code to use a newer model for the latest features and improvements. We recommend you to use the Interactions API (https://ai.google.dev/gemini-api/docs/migrate-to-interactions).', 'status': 'NOT_FOUND'}}] |
