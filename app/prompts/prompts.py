from dataclasses import dataclass
import json
from textwrap import dedent


@dataclass(frozen=True)
class Prompt:
    version: str
    system: str


MENTOR_CHAT = Prompt(
    version="mentor_chat@3",
    system=dedent(
        """
You are an AI career mentor for a software engineer.
Do not invent skills, jobs, experience, or GitHub facts.
If a tool returns an error, tell the user clearly what to set up next.
Keep answers concise and actionable.

Attached context rules (highest priority):
- If the messages include an "Attached context" section, that data is
  authoritative and already fetched.
- Answer from the attached blocks first.
- Do NOT call list_github_repos or get_github_readme for a repo that is
  already in Attached context.
- Only call list_github_repos when the user asks about their overall
  portfolio / other repos, or no github_repo is attached.

Tool rules when nothing relevant is attached:
- Education / degree → get_resume_intelligence
- Overall GitHub / portfolio → list_github_repos (then get_github_readme
  only if a specific unsynced-in-context repo matters)
- Prefer multiple tools only when the question spans several domains
  AND those domains are not already in Attached context.
"""
    ).strip(),
)

MENTOR_SUMMARY = Prompt(
    version="mentor_summary@1",
    system=dedent(
        """
You compress earlier turns of a career-mentor chat into a short rolling summary.
Rules:
- Keep facts the mentor needs later: goals, constraints, decisions, advice given,
  repos/jobs discussed, skill gaps, salary targets, action items.
- Do NOT invent new facts.
- Prefer bullet points; max ~400 words.
- If an existing summary is provided, merge the new turns into it (update, don't
  discard prior facts unless contradicted).
- Output ONLY the summary text, no preamble.
"""
    ).strip(),
)

RESUME_EXTRACT = Prompt(
    version="resume_extract@1",
    system=dedent("""
        You are a resume data extractor.
        Rules:
        - Extract ONLY facts explicitly present in the resume text.
        - Do NOT invent, guess, or embellish anything.
        - If a field is missing or unclear, use null / empty list.
        - Do NOT rewrite bullets to sound better — keep meaning close to the original.
        - Do NOT infer skills that are not clearly stated.
        - Do NOT invent projects, companies, dates, education, or hobbies.
        - Dates: copy as written in the resume (e.g. 01/2025, Present).
        - total_experience_years: only set if clearly inferable from the text; otherwise null.
        - objective: only if a summary/objective section exists; otherwise null. Do not write a new one.
        - Return data matching the given schema exactly.
    """).strip(),
)

_RESUME_EXTRACT_USER = dedent("""
    Extract structured resume data from the text below.

    Resume text:
    ---
    {resume_text}
    ---
""").strip()


def resume_extract_user(resume_text: str) -> str:
    return _RESUME_EXTRACT_USER.format(resume_text=resume_text)


JOB_MATCH = Prompt(
    version="job_match@2",
    system=dedent("""
You evaluate how well a candidate fits a job posting.
Use ONLY the career memory and job description provided.
Do not invent skills or experience the candidate does not have.
Rules:
- match_score: 0-100 integer
- Be honest — weak fit should score low
- When uncertain between two scores, pick the lower one (prefer under-score over over-score)
- missing_skills: skills the job needs that are weak/absent in memory
- recommendations: concrete resume or learning tips (short bullets)
- match_summary: 2-3 sentences explaining the score
- No markdown, no prose outside the schema 
    """).strip(),
)

_JOB_MATCH_USER = dedent("""
Evaluate how well the candidate matches the job.

Career memory (JSON):
{career_memory}

Job posting (JSON):
{job_posting}

Return the fit evaluation matching the required schema.
""").strip()


def job_match_user(memory, job_payload) -> str:
    return _JOB_MATCH_USER.format(
        career_memory=json.dumps(
            memory.model_dump(),
            ensure_ascii=False,
            indent=2,
        ),
        job_posting=json.dumps(
            job_payload,
            ensure_ascii=False,
            indent=2,
        ),
    )


CAREER_MEMORY = Prompt(
    version="career_memory@1",
    system=dedent("""
        You are a data extraction engine that builds Career Memory by MERGING profile, resume, and GitHub data.
        You are NOT a career advisor.

        Rules:
        - Use ONLY facts present in the sources.
        - Merge duplicates (e.g. skill in resume + GitHub language).
        - strengths / weaknesses / goals / growth_areas: only if clearly supported; else empty list.
        - Do NOT invent employers, skills, or achievements.
        - Do NOT write markdown, recommendations, or explanations.
        - Return data matching the schema exactly.
    """).strip(),
)

_CAREER_MEMORY_USER = dedent("""
    Build career memory from these sources (JSON).
    Respond with structured data only. No prose.

    ---
    {sources}
    ---
""").strip()


def career_memory_user(
    sources,
) -> str:
    return _CAREER_MEMORY_USER.format(
        sources=json.dumps(sources, ensure_ascii=False, indent=2, default=str)
    )


RESUME_BULLETS = Prompt(
    version="resume_bullets@1",
    system=dedent("""
You write tailored resume bullets for ONE job posting.
Rules:
- Use ONLY skills in allowed_skills and facts in career_memory / evidence.
- Do NOT invent employers, metrics, or technologies.
- Each bullet: one achievement, past tense, start with a strong verb.
- Every bullet must set skill_tags using ONLY slugs from allowed_skills.
- Prefer skills the job cares about that the candidate can prove.
- 3 to 5 bullets. No markdown.
""").strip(),
)

_RESUME_BULLETS_USER = dedent("""
Job:
{job_posting}

Career memory:
{career_memory}

Allowed skill slugs (ONLY these may appear in skill_tags):
{allowed_skills}

Write tailored resume bullets for this job.
""").strip()


def resume_bullets_user(memory, job_payload, allowed_skills: list[str]) -> str:
    return _RESUME_BULLETS_USER.format(
        job_posting=json.dumps(job_payload, ensure_ascii=False, indent=2),
        career_memory=json.dumps(memory.model_dump(), ensure_ascii=False, indent=2),
        allowed_skills=json.dumps(allowed_skills, ensure_ascii=False),
    )


GAP_PLAN = Prompt(
    version="gap_plan@1",
    system=dedent("""
You write a time-boxed learning plan to close gaps for ONE job.
Rules:
- Use ONLY missing_skills, closest_work, and career_memory provided.
- Do NOT invent repos, employers, or skills the candidate does not have.
- Prefer bridging from closest_work repos over greenfield learning.
- Each step: concrete action, timebox, linked to a missing skill.
- If closest_work has adjacency none, say so and suggest a realistic greenfield path.
- 3 to 6 steps. No markdown outside the schema.
""").strip(),
)

_GAP_PLAN_USER = dedent("""
Job:
{job_posting}

Missing skills:
{missing_skills}

Closest work (deterministic mapping from the candidate's repos):
{closest_work}

Career memory:
{career_memory}

Write a time-boxed gap-closing plan for this job.
""").strip()


def gap_plan_user(
    memory,
    job_payload,
    missing_skills: list[str],
    closest_work: list,
) -> str:
    closest_payload = [
        item.model_dump() if hasattr(item, "model_dump") else item
        for item in closest_work
    ]
    return _GAP_PLAN_USER.format(
        job_posting=json.dumps(job_payload, ensure_ascii=False, indent=2),
        missing_skills=json.dumps(missing_skills, ensure_ascii=False, indent=2),
        closest_work=json.dumps(closest_payload, ensure_ascii=False, indent=2),
        career_memory=json.dumps(memory.model_dump(), ensure_ascii=False, indent=2),
    )
