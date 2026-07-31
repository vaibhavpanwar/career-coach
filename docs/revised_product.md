# Revised Product

> What this product is after the POC. Supersedes the product framing in
> `requirement.md`. The build sequence lives in `revised_plan.md`.

---

# Status

The POC is done and running end to end: auth, profile, resume upload and
analysis, GitHub OAuth and sync, career memory, job search, LLM job
evaluation, and a tool-calling mentor chat — with a deployed frontend.

The POC proved the flow works. It did not prove the product is
differentiated. This document fixes that.

---

# The problem with the POC framing

The POC is an "AI job matcher". That market is saturated. LinkedIn, Naukri,
and a dozen AI resume tools already do resume parsing, job matching, and
career Q&A. Nothing in the POC is hard to copy, because everything it uses —
a resume and a job description — is available to everyone.

There is exactly one input this product has that competitors do not:
**the user's GitHub account**.

---

# Thesis

> Your resume says what you claim. Your GitHub shows what you built.
> We find the gap.

Every design decision below follows from that one sentence.

The product is not "AI reads your resume". It is **evidence reconciliation**:
take two independent accounts of a person's skills — what they wrote about
themselves, and what they actually shipped — and reconcile them.

That produces three categories, and each has real user value:

| Category | Definition | Why the user cares |
|---|---|---|
| **Proven** | Claimed on resume, backed by GitHub evidence | Safe to lead with in interviews |
| **Hidden strength** | Present in GitHub, absent from resume | Free resume upgrade they didn't know they had |
| **Unproven claim** | Claimed on resume, no supporting evidence | Where they get caught in interviews |

The second and third categories do not exist in any competing product,
because no competitor has the evidence side of the ledger.

---

# Who it is for

Primary: **working software engineers with 2-10 years of experience who push
code to GitHub and are actively or passively job hunting.**

This is a narrow audience on purpose. The whole thesis collapses without a
GitHub account with real activity in it. Non-engineers, students with empty
profiles, and engineers whose work is entirely in private company repos are
explicitly out of scope for now.

---

# Product surface

Seven screens. The interactive wireframe is the source of truth for layout;
this section defines behaviour and intent.

## 1. Onboarding

One required action: drop a resume PDF. Everything the POC asked for
separately — profile fields, analysis trigger, career memory build — happens
automatically from that one upload.

GitHub connect is offered immediately after, framed as unlocking the
evidence side ("without it we can only read your claims"), but it is
optional. A resume-only user must still get a usable product on day one,
clearly labelled as partial.

**Why it changed:** the POC required roughly eight sequential actions before
the user saw any value. Real users abandon well before that.

## 2. Career Snapshot (home)

A single screen answering "what should I do today". Contains:

- Target role selector — drives everything else on the page
- Four numbers: role readiness, proven skills, unproven claims, hidden
  strengths
- A short "needs attention" list where every item links to a concrete action

Readiness is **composed**, not asked from an LLM: it is a function of how
many of the target role's expected skills are proven, claimed-only, or
missing. A number the user can trace back to evidence is worth far more than
a confident number they cannot.

## 3. Proof Profile

The differentiated screen, and the one to build first.

A filterable table of every skill with: whether the resume claims it, what
GitHub evidence exists (repo count, share of code, recency), and the
resulting verdict. Every evidence cell links to the actual repo.

This replaces "Career Memory" as the user-facing concept. Career memory
remains internally as the LLM-facing summary, but users never see that term —
it describes an implementation, not a benefit.

## 4. Job Feed

Ranked jobs with match percentage and a one-line reason visible inline
("Strong: TypeScript, Node.js · Missing: Kubernetes").

The ranking on this screen is **deterministic skill overlap** computed from
the Proof Profile — no LLM call per listing. LLM evaluation is reserved for
the Gap Report, which the user opens deliberately. This keeps the feed fast
and keeps LLM spend proportional to intent.

## 5. Gap Report

The screen that produces action, opened from a job.

- Match score with a breakdown of which required skills are met
- Each missing skill paired with **the closest thing the user has actually
  built**, sourced from their own repos, plus a rough effort estimate
- **Tailored resume bullets** for that specific posting, copyable
- A gap-closing plan
- Apply tracking

"Closest work" is the part that makes this different from generic advice.
"Learn Kubernetes" is worthless. "Your career-coach repo runs as a single
uvicorn process — containerise it and deploy to EKS" is a weekend of work
with a clear finish line.

## 6. Mentor Chat

The tool-calling agent from the POC, with three changes:

- **Manual context attach** — the user can attach a repo, saved job, or their
  resume from a dropdown, `@`-mention style. This bypasses the agent's need to
  guess, and bypasses the repo list cap that can hide low-star repos from the
  agent entirely.
- **Streaming** with visible tool-call status, instead of a blocking request
  that can take 15-30 seconds.
- **Grounded suggested prompts** derived from the user's own data.

## 7. Pipeline

Kanban over the job statuses the POC already models. Adds follow-up nudges
based on `applied_at`, which is the mechanism that makes users return weekly.

---

# Feature decisions

## New

| Feature | Rationale |
|---|---|
| Hidden strengths (GitHub minus resume) | The most shareable insight in the product. Structurally impossible for competitors without GitHub access. |
| Unproven claims (resume minus GitHub) | Interview-prep value. Directly actionable. |
| Skill evidence with provenance | Turns every claim into something traceable. Underpins the three categories above. |
| Tailored resume bullets per job | The single most requested capability among job seekers. Primary retention driver. |
| "Closest work" gap mapping | Converts generic advice into a specific next step using the user's own repos. |
| Follow-up nudges on the pipeline | The reason to come back weekly. Without it this is a one-time-use tool. |

## Changed

| Today | Revised | Reason |
|---|---|---|
| Manual profile form as a required step | Inferred from resume, editable inline | Removes a step where users drop off |
| "Career Memory" as a user-facing concept | "Proof Profile" | Implementation term vs. benefit term |
| LLM evaluation only on explicit user action | Deterministic rank in the feed, LLM only in Gap Report | Value appears earlier, spend stays bounded |
| GitHub sync as a mandatory step | Optional enrichment with an explicit payoff | Resume-only users still get day-one value |
| Job search country hardcoded to `in` | Derived from profile | Correctness, and a prerequisite for any non-India user |

## Explicitly not doing

These are deliberately excluded to keep the product coherent. Several are
worth learning — as separate focused projects, not bolted onto this one.

- **Fine-tuning.** Nothing in this product needs a custom model.
- **Document-upload RAG.** The user's context already lives in structured
  form. Retrieval only earns its place if a single attached document exceeds
  the context budget, which manual context selection largely avoids.
- **Multi-agent orchestration.** One agent with good tools is the right shape
  here. Splitting it would add coordination cost and no user value.
- **Auto-apply / bulk applications.** Low-trust, high-risk, and it degrades
  the product into spam tooling.
- **Scraping LinkedIn or private company code.** Legally and ethically out.

---

# Positioning

Name and one-liner matter more than any single feature. "AI Career Mentor"
describes everything and nothing.

> **Your resume says what you claim. Your GitHub shows what you built.
> We find the gap.**

That line works unchanged in the README, on a landing page, and as an
interview answer.

---

# What "done" means

The product is working if a user who connects a resume and GitHub can, within
two minutes, answer three questions they could not answer before:

1. Which of my skills can I actually prove?
2. What have I built that isn't on my resume?
3. For this specific job, what is missing and what do I do about it?

Everything in `revised_plan.md` exists to serve those three questions.
