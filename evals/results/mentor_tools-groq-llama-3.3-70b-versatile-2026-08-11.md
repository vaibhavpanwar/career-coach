# Mentor tools eval

- date: `2026-08-11`
- platform: `groq`
- base_url: `https://api.groq.com/openai/v1`
- model: `llama-3.3-70b-versatile`
- prompt_version: `mentor_chat@3`
- goldens: `evals/goldens/mentor_tools.jsonl`
- cases_run: `15`
- scored_non_ambiguous: `12`
- micro_precision: `0.833`
- micro_recall: `1.000`
- micro_f1: `0.909`
- p50_latency_ms: `5377`
- target: tool-selection F1 ≥ 0.80 (non-ambiguous)

| id | ambiguous | expected | actual | f1 | notes |
|---|---|---|---|---|---|
| mt_01 | false | ['get_career_memory'] | ['get_career_memory'] | 1.00 | memory lookup |
| mt_02 | false | ['get_profile'] | ['get_profile'] | 1.00 | profile |
| mt_03 | false | ['get_resume_intelligence'] | ['get_resume_intelligence'] | 1.00 | resume intel |
| mt_04 | false | ['list_user_jobs'] | ['list_user_jobs'] | 1.00 | job list |
| mt_05 | false | ['get_user_job'] | ['get_user_job'] | 1.00 | single job |
| mt_06 | false | ['get_github_connection'] | ['get_github_connection'] | 1.00 | gh connection |
| mt_07 | false | ['list_github_repos'] | ['list_github_repos'] | 1.00 | repo list |
| mt_08 | False | ['get_github_readme'] | ERROR |  | BadRequestError: Error code: 400 - {'error': {'message': 'tool call validation failed: parameters for tool get_github_readme did not match schema: errors: [`/repo_id`: expected integer, but got string]', 'type': 'invalid_request_error', 'code': 'tool_use_failed', 'failed_generation': '<function=get_github_readme>{"repo_id": "career-coach"}</function>'}} |
| mt_09 | false | ['get_career_memory', 'list_user_jobs'] | ['get_career_memory', 'list_user_jobs'] | 1.00 | multi-tool |
| mt_10 | false | ['get_career_memory', 'get_resume_intelligence'] | ['get_career_memory', 'get_resume_intelligence'] | 1.00 | multi-tool |
| mt_11 | false | ['get_career_memory', 'list_github_repos'] | ['get_career_memory', 'list_github_repos'] | 1.00 | repos + memory |
| mt_12 | false | [] | ['get_career_memory', 'get_profile', 'get_resume_intelligence'] | 0.00 | no tool needed — general advice |
| mt_13 | true | [] | [] | 1.00 | no data tool; soft/ambiguous |
| mt_14 | true | [] | ['get_career_memory', 'get_github_connection', 'get_profile', 'list_user_jobs'] | 0.00 | too vague; mark ambiguous |
| mt_15 | false | ['get_career_memory', 'get_user_job'] | ['get_career_memory', 'get_user_job'] | 1.00 | job + memory |
