# Mentor tools eval

- date: `2026-08-11`
- platform: `google_ai_studio`
- base_url: `https://generativelanguage.googleapis.com/v1beta/openai`
- model: `gemini-2.5-flash-lite`
- prompt_version: `mentor_chat@3`
- goldens: `evals/goldens/mentor_tools.jsonl`
- cases_run: `5`
- scored_non_ambiguous: `0`
- micro_precision: `n/a`
- micro_recall: `n/a`
- micro_f1: `n/a`
- p50_latency_ms: `359`
- target: tool-selection F1 ≥ 0.80 (non-ambiguous)

| id | ambiguous | expected | actual | f1 | notes |
|---|---|---|---|---|---|
| mt_01 | False | ['get_career_memory'] | ERROR |  | NotFoundError: Error code: 404 - [{'error': {'code': 404, 'message': 'This model models/gemini-2.5-flash-lite is no longer available to new users. Please update your code to use a newer model for the latest features and improvements. We recommend you to use the Interactions API (https://ai.google.dev/gemini-api/docs/migrate-to-interactions).', 'status': 'NOT_FOUND'}}] |
| mt_02 | False | ['get_profile'] | ERROR |  | NotFoundError: Error code: 404 - [{'error': {'code': 404, 'message': 'This model models/gemini-2.5-flash-lite is no longer available to new users. Please update your code to use a newer model for the latest features and improvements. We recommend you to use the Interactions API (https://ai.google.dev/gemini-api/docs/migrate-to-interactions).', 'status': 'NOT_FOUND'}}] |
| mt_03 | False | ['get_resume_intelligence'] | ERROR |  | NotFoundError: Error code: 404 - [{'error': {'code': 404, 'message': 'This model models/gemini-2.5-flash-lite is no longer available to new users. Please update your code to use a newer model for the latest features and improvements. We recommend you to use the Interactions API (https://ai.google.dev/gemini-api/docs/migrate-to-interactions).', 'status': 'NOT_FOUND'}}] |
| mt_04 | False | ['list_user_jobs'] | ERROR |  | NotFoundError: Error code: 404 - [{'error': {'code': 404, 'message': 'This model models/gemini-2.5-flash-lite is no longer available to new users. Please update your code to use a newer model for the latest features and improvements. We recommend you to use the Interactions API (https://ai.google.dev/gemini-api/docs/migrate-to-interactions).', 'status': 'NOT_FOUND'}}] |
| mt_05 | False | ['get_user_job'] | ERROR |  | NotFoundError: Error code: 404 - [{'error': {'code': 404, 'message': 'This model models/gemini-2.5-flash-lite is no longer available to new users. Please update your code to use a newer model for the latest features and improvements. We recommend you to use the Interactions API (https://ai.google.dev/gemini-api/docs/migrate-to-interactions).', 'status': 'NOT_FOUND'}}] |
