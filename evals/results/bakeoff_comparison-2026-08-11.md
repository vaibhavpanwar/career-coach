# Bake-off comparison (collectible) — 2026-08-11

This file uses **every run we logged today**: local baselines, short cloud slices,
Gemini successful short data, Gemini full-suite quota failure, Groq/OpenRouter full
suites, and model-availability failures. Incomplete runs are kept as evidence —
especially reliability / quota — not discarded.

Skill aliases: `30/30` accuracy (deterministic DB). Not part of LLM ranking.

---

## 1. Contenders

| Label | Platform | Model | Role in bake-off |
|---|---|---|---|
| Local | Ollama | `qwen3.5:9b` | Dev baseline (full suites) |
| OpenRouter | `openrouter` | `qwen/qwen3.7-flash` | Cloud A (short + full) |
| Groq | `groq` | `llama-3.3-70b-versatile` | Cloud B (short + full) |
| Gemini 3.5 | `google_ai_studio` | `gemini-3.5-flash` | Cloud C (short OK → full 429) |
| Gemini 2.5* | `google_ai_studio` | `gemini-2.5-flash` / `flash-lite` | Failed availability (404) |

\* Listed because we attempted them; they never produced scores for new-user keys.

---

## 2. Run inventory (what we actually executed)

| # | Wave | What ran | Outcome |
|---|---|---|---|
| 1 | Local smoke | Job match `--limit 5` (easy-only) | MAE **4.20** |
| 2 | Local full | Job 25 + resume 10 + mentor 15 | All complete |
| 3 | OpenRouter short | Job 5 ids + resume 3 + mentor 5 | Complete |
| 4 | Groq short (1st try) | Structured calls | Failed: `reasoning_effort` rejected → fixed in `app/helpers/ai.py` |
| 5 | Groq short (retry) | Same short ids | Complete |
| 6 | Gemini 2.5-lite / 2.5 | Short attempts | **404** “no longer available to new users” |
| 7 | Gemini 3.5 short | Job 5 + resume 3 + mentor 5 | Complete (usable Gemini quality signal) |
| 8 | Gemini 3.5 full | Job 25 → resume 10 → mentor 15 | Job scored **9/22** then **429 @ 20 RPD**; resume/mentor all 429 |
| 9 | Groq full | Job 25 + resume 10 + mentor 15 | Complete, no quota halt |
| 10 | OpenRouter full | Job 25 + resume 10 + mentor 15 | Near-complete; **1×429** on `jm_09`, then recovered |

Short job ids (shared): `jm_01, jm_06, jm_11, jm_15, jm_23`  
Short resume: first 3 goldens · Short mentor: first 5 goldens

> Note: Gemini 3.5 short result files were later overwritten by the full-run 429 artifacts
> (same filenames). Short Gemini numbers below are from the successful short session
> logs (wave 7). All other numbers are from files still on disk under `evals/results/`.

---

## 3. Comparable short slice (same ids — best apples-to-apples)

| Metric | Target | Local* | OpenRouter | Groq | Gemini 3.5 |
|---|---|---|---|---|---|
| Job MAE (4 scored + refuse) | &lt; 12 | — (full only) | **11.75** | **8.50** | **13.75** |
| Job refuse | — | — | 1/1 | 1/1 | 1/1 |
| Resume F1 (n=3) | — | — | **1.000** | **1.000** | **0.977** |
| Resume p50 | lower | — | 2.1s | **1.0s** | 4.3s |
| Mentor F1 (n=5) | ≥ 0.80 | — | **1.000** | **1.000** | **1.000** |
| Mentor p50 | lower | — | 1.0s | **0.34s** | 1.5s |

\* Local was not re-run on this exact short id set; see full-suite + aligned subset below.

**Short-slice read:** Groq best job MAE + fastest mentor/resume. Gemini quality OK on
mentor/resume short, but **worst job MAE** on the mixed hard slice. OpenRouter middle.

---

## 4. Full-suite scoreboard (complete runs)

| Metric | Target | Local | Groq | OpenRouter | Gemini 3.5 full |
|---|---|---|---|---|---|
| Job MAE | &lt; 12 | **6.77** (22/22) | **6.23** (22/22) | **6.33** (21/22) | **5.67*** (9/22) |
| Job refuse | 100% | 3/3 | 3/3 | 3/3 | 3/3 |
| Resume P / R / F1 | ≥0.85 / ≥0.90 | 0.982 / 0.964 / **0.973** | 1.000 / 0.911 / 0.953 | 0.982 / 0.982 / **0.982** | n/a (0/10 · 429) |
| Resume p50 | — | 12.4s | 9.9s | 19.0s | n/a |
| Mentor F1 | ≥ 0.80 | **0.909** | **0.909** | **0.903** | n/a (0/15 · 429) |
| Mentor p50 | — | 8.0s | 5.4s | **1.5s** | n/a |
| Suite completed? | yes | **yes** | **yes** | mostly | **no** |

\* Gemini full MAE is **optimistic / not fair** — only `jm_01`–`jm_09` before quota
(skewed easier; hard cases never scored).

### Aligned subset: same `jm_01`–`jm_09` from disk (fairer than raw Gemini MAE)

| | Gemini partial | Groq full | OpenRouter full | Local full |
|---|---|---|---|---|
| MAE on `jm_01`–`jm_09` | 5.67 | **4.33** | 7.00† | 6.00 |

† OpenRouter missing `jm_09` (429) → MAE over 8 scored rows.

**Aligned read:** On the only job window Gemini finished, **Groq still wins** (4.33 vs 5.67).

---

## 5. Gemini story (use all of it — short success + full failure)

### 5a. What worked (short wave)

Before quota exhaustion, Gemini 3.5 Flash **did** clear short mentor/resume bars:

- Mentor short F1 **1.00**, p50 ~1.5s  
- Resume short F1 **0.977**, p50 ~4.3s (one extra `ci/cd` FP)  
- Job short MAE **13.75** — weakest of the three clouds on mixed difficulty  

So Gemini is not “bad at tools/extract” on tiny samples; it is **weakest on calibrated
job match** in our short hard slice, and **unusable for full demos on free tier**.

### 5b. What failed (full wave) — also a bake-off signal

| Signal | Detail |
|---|---|
| Hard quota | `gemini-3.5-flash` free = **20 RPD** |
| Where it died | After prior short/probes + full `jm_01`–`jm_09`, **`jm_10` → 429** |
| Cascaded | Resume 10/10 ERROR, mentor 15/15 ERROR |
| Older models | `gemini-2.5-flash` / `flash-lite` → **404** for new users |

Treat “died at 20 requests/day” as a **first-class reliability metric**, not a footnote.

### 5c. Gemini 2.5 attempts (availability)

| Model | Result |
|---|---|
| `gemini-2.5-flash-lite` | 404 new-user block |
| `gemini-2.5-flash` | 404 new-user block |

No quality comparison possible; documents that “Flash” id ≠ stable for new AI Studio keys.

---

## 6. Reliability matrix (quota / errors / recovery)

| Platform | Hard daily cliff? | Mid-run flake? | Recovered? | Demo risk |
|---|---|---|---|---|
| Local | no | no | n/a | low (speed/UX) |
| Groq | not hit today | no | n/a | **lowest among clouds** |
| OpenRouter | soft shared-pool | yes (`jm_09` 429) | yes | medium |
| Gemini free 3.5 | **yes — 20 RPD** | yes (hard stop) | no same day | **highest** |

Harness lesson: rate-limit / unavailable-model failures are valid bake-off outcomes.

---

## 7. Quality failure modes (from complete suites)

| Case | Local | Groq | OpenRouter | Gemini |
|---|---|---|---|---|
| `rs_05` skills-in-bullets | small REST naming | **empty extract** | small REST naming | short OK; full 429 |
| `mt_08` readme tool | wrong/extra tools | tool-arg **400** | wrong tool | short OK; full 429 |
| `mt_12` no-tool advice | sometimes tools | over-called 3 tools | **correct []** | short OK; full 429 |
| `jm_19` transfer fit | abs 3 | abs **22** | abs **2** | not reached in full |
| Hard mismatches | generally good | good | good | short slice too harsh (MAE 13.75) |

---

## 8. Local baseline (keep in the picture)

| Suite | Local `qwen3.5:9b` |
|---|---|
| Job MAE | 6.77 (full) · easy-only smoke 4.20 |
| Resume F1 | 0.973 |
| Mentor F1 | 0.909 |
| Cost | free |
| Role | Dev / offline iteration — already clears bars |

Local proves the harness and prompts are sound without cloud spend.

---

## 9. Decision (using short + partial + full evidence)

### Primary prod pin: **Groq `llama-3.3-70b-versatile`**

| Evidence layer | Groq result |
|---|---|
| Short hard job slice | Best MAE (8.50 vs OR 11.75 vs Gemini 13.75) |
| Short latency | Fastest mentor (0.34s) + resume (1.0s) |
| Aligned `jm_01`–`jm_09` | Best MAE (4.33), beats Gemini’s partial window |
| Full suites | Complete; MAE 6.23; mentor F1 0.909; resume clears bar |
| Reliability | No quota halt in full bake-off |

Caveats (fix later, don’t switch platform for these alone):
- `rs_05` empty extract · `mt_08` schema · `mt_12` over-tools · `jm_19` outlier

### Backup cloud: **OpenRouter `qwen/qwen3.7-flash`**

- Best full resume F1 (0.982) and fast mentor p50 on full (1.5s)  
- Job MAE almost ties Groq (6.33 vs 6.23) but short hard slice + shared-pool 429 worse  
- Use if Groq down / need alternate vendor

### Dev: **Ollama `qwen3.5:9b`**

- Keep for free iteration; metrics already pass targets

### Gemini free: **not a prod pin (today)**

Include its successful short data: mentor/resume look fine on n=3/5, job calibration
weaker. Full-suite **20 RPD** makes evaluate+mentor demos fail mid-flow. Reconsider
only after paid/higher quota **and** a complete full re-run.

---

## 10. Suggested pins

```bash
# prod / live demo
OPENAI_BASE_URL=https://api.groq.com/openai/v1
OPENAI_MODEL=llama-3.3-70b-versatile

# dev
# OPENAI_BASE_URL=http://localhost:11434/v1
# OPENAI_MODEL=qwen3.5:9b
```

---

## 11. Source artifacts

**Full / partial on disk**
- `job_match-groq-llama-3.3-70b-versatile-2026-08-11.md`
- `resume_skills-groq-llama-3.3-70b-versatile-2026-08-11.md`
- `mentor_tools-groq-llama-3.3-70b-versatile-2026-08-11.md`
- `job_match-openrouter-qwen_qwen3.7-flash-2026-08-11.md` (+ quota_note)
- `resume_skills-openrouter-qwen_qwen3.7-flash-2026-08-11.md`
- `mentor_tools-openrouter-qwen_qwen3.7-flash-2026-08-11.md`
- `job_match-google_ai_studio-gemini-3.5-flash-2026-08-11.md` (partial + 20 RPD note)
- `resume_skills-google_ai_studio-gemini-3.5-flash-2026-08-11.md` (all 429)
- `mentor_tools-google_ai_studio-gemini-3.5-flash-2026-08-11.md` (all 429)
- `qwen3.5_9b-2026-08-11.md`, `resume_skills-qwen3.5_9b-…`, `mentor_tools-qwen3.5_9b-…`
- `skill_aliases-deterministic-2026-08-11.md`
- Gemini 2.5* 404 result stubs under `*-gemini-2.5-*`

**Short Gemini 3.5 (wave 7)** — session log; files overwritten by wave 8:
- Job MAE 13.75 · Resume F1 0.977 @ 4.3s · Mentor F1 1.00 @ 1.5s
