# Mentor context modes (Day 9)

- date: `2026-08-12`
- platform: `groq`
- base_url: `https://api.groq.com/openai/v1`
- model: `llama-3.3-70b-versatile`
- prompt_version: `mentor_chat@3`
- cases: `5` × 2 modes
- tools_only avg_latency_ms: `1478`
- attachments_only avg_latency_ms: `1166`
- tools_only tokens_in_sum: `5133`
- attachments_only tokens_in_sum: `1953`
- tools_only memory_marker_hits: `0`
- attachments_only memory_marker_hits: `16`
- tools_only tool_calls: `7`

## Winner

attachments_only wins when the needed facts are already attached: similar/better memory marker hits (16 vs 0), avg latency 1166ms vs 1478ms, and no tool round.

| id | mode | latency_ms | tokens_in | tokens_out | tools | memory_hits | preview / error |
|---|---|---|---|---|---|---|---|
| cx_01 | tools_only | 484 | 1026 | 11 | get_career_memory | 0 | — |
| cx_01 | attachments_only | 366 | 390 | 42 | — | 5 | Your strongest skills are listed under "strengths" in your career memory: API design and backend ownership. However, your skills list also includes technical sk |
| cx_02 | tools_only | 408 | 1028 | 11 | get_career_memory | 0 | — |
| cx_02 | attachments_only | 514 | 392 | 57 | — | 5 | Based on your career memory, the role that looks closest for you is "Backend Engineer", as it is listed under "recommended_roles". This aligns with your skills  |
| cx_03 | tools_only | 379 | 1025 | 11 | get_career_memory | 0 | — |
| cx_03 | attachments_only | 614 | 389 | 68 | — | 1 | Comparing your strengths ("API design", "backend ownership") and growth areas ("system design"), there's a related but distinct gap: while you excel in API desi |
| cx_04 | tools_only | 503 | 1029 | 11 | get_career_memory | 0 | — |
| cx_04 | attachments_only | 1646 | 393 | 52 | — | 4 | You have 3 years of experience with Python/FastAPI backend, Postgres, and Docker, which serves as proof of your backend skills. Additionally, your strengths inc |
| cx_05 | tools_only | 5616 | 1025 | 28 | get_career_memory,get_resume_intelligence,list_user_jobs | 0 | — |
| cx_05 | attachments_only | 2689 | 389 | 119 | — | 1 | To prepare for a generic behavioral interview, review your past experiences and be ready to give specific examples of times when you demonstrated your skills, s |
