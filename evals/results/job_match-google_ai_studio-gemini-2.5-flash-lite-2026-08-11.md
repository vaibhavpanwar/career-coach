# Job match eval

- date: `2026-08-11`
- platform: `google_ai_studio`
- base_url: `https://generativelanguage.googleapis.com/v1beta/openai`
- model: `gemini-2.5-flash-lite`
- prompt_version: `job_match@1`
- goldens: `evals/goldens/job_match.jsonl`
- cases_run: `5`
- scored_cases: `0`
- MAE: `n/a` (no scored cases)
- refuse_accuracy: `1/1`
- target_MAE: `< 12`

| id | difficulty | expected | actual | abs_error | notes |
|---|---|---|---|---|---|
| jm_01 | easy | 92 | ERROR |  | InstructorRetryException: Error code: 404 - [{'error': {'code': 404, 'message': 'This model models/gemini-2.5-flash-lite is no longer available to new users. Please update your code to use a newer model for the latest features and improvements. We recommend you to use the Interactions API (https://ai.google.dev/gemini-api/docs/migrate-to-interactions).', 'status': 'NOT_FOUND'}}] |
| jm_06 | medium | 52 | ERROR |  | InstructorRetryException: Error code: 404 - [{'error': {'code': 404, 'message': 'This model models/gemini-2.5-flash-lite is no longer available to new users. Please update your code to use a newer model for the latest features and improvements. We recommend you to use the Interactions API (https://ai.google.dev/gemini-api/docs/migrate-to-interactions).', 'status': 'NOT_FOUND'}}] |
| jm_11 | medium | 34 | ERROR |  | InstructorRetryException: Error code: 404 - [{'error': {'code': 404, 'message': 'This model models/gemini-2.5-flash-lite is no longer available to new users. Please update your code to use a newer model for the latest features and improvements. We recommend you to use the Interactions API (https://ai.google.dev/gemini-api/docs/migrate-to-interactions).', 'status': 'NOT_FOUND'}}] |
| jm_15 | hard | 26 | ERROR |  | InstructorRetryException: Error code: 404 - [{'error': {'code': 404, 'message': 'This model models/gemini-2.5-flash-lite is no longer available to new users. Please update your code to use a newer model for the latest features and improvements. We recommend you to use the Interactions API (https://ai.google.dev/gemini-api/docs/migrate-to-interactions).', 'status': 'NOT_FOUND'}}] |
| jm_23 | insufficient | null | REFUSED |  | JD too thin (<200 chars); expect JOB_DESCRIPTION_INSUFFICIENT |
