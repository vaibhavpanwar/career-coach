# Product

What career-coach does and how users move through it.

---

## Thesis

> Your resume says what you claim. Your GitHub shows what you built. We find the gap.

The product reconciles **two evidence sources**:

| Category | Meaning |
|---|---|
| **Proven** | On resume + backed by GitHub |
| **Hidden strength** | On GitHub, missing from resume |
| **Unproven claim** | On resume, no GitHub evidence |

---

## Who it's for

Software engineers (≈2–10 YOE) with a **public GitHub** who are job hunting. Resume-only users still get value, labelled as partial.

---

## User journey (happy path)

```
1. Sign up / login
2. Upload resume PDF
      → background: resume_analyze (skills, summary)
      → career memory build
3. (Optional) Connect GitHub
      → background: github_sync
      → proof profile / repo skills
4. Search jobs (JSearch)
      → deterministic overlap score from skills
5. Open a job → Gap report (LLM)
      → match breakdown, bullets, gap plan
6. Mentor chat
      → attach resume / job / repo as context
      → streaming replies + tools
7. Pipeline
      → move jobs: saved → applied → interview → offer
```

---

## Main surfaces (frontend)

| Screen | Backend mainly uses |
|---|---|
| Onboarding | `/auth`, `/resume`, `/profile` |
| Career snapshot / home | proof profile + job stats |
| Proof profile | `/proof-profile`, skills tables |
| Job feed | `/jobs/search`, overlap scoring |
| Gap report | `/jobs/{id}/evaluate`, `/bullets`, `/gap-plan` |
| Mentor | `/mentor/*` streaming |
| Pipeline | `/jobs` status updates |

Detailed UX spec (wireframes): [learning/revised_product.md](learning/revised_product.md).

---

## Key product rules

1. **Resume upload is the main onboarding action** — not a long form first.
2. **Job feed ranking is deterministic** (skill overlap) — cheap and fast.
3. **LLM on demand** — gap report, mentor, resume analyze; not per search row.
4. **GitHub is the differentiator** — proof profile is the hero screen.
5. **Mentor context is manual attach** — user picks repo/job/resume; agent doesn't guess.

---

## Async work users see

Long tasks return `202` + `background_jobs` id:

- GitHub sync
- Resume analyze
- Proof profile rebuild

Frontend polls `/background-jobs/{id}` until `succeeded` or `failed`.

---

## Live demo checklist

- [ ] API: https://career-coach-api.vaibhavpanwar.com/docs
- [ ] FE on Vercel with correct `ALLOWED_ORIGINS`
- [ ] GitHub OAuth callback URL matches prod API
- [ ] 1–2 seed accounts with resume + optional GitHub
- [ ] Groq (or chosen LLM) key funded for demo traffic

---

## Related

- Tables & services: [architecture.md](architecture.md)
- Original requirements: [learning/requirement.md](learning/requirement.md)
- Build phases: [learning/revised_plan.md](learning/revised_plan.md)
