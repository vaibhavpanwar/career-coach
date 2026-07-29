import json

from app.helpers.ai import extract_structured
from app.schemas.career_memory import CareerMemoryResponse
from app.schemas.user_job import JobMatchResult


SYSTEM_PROMPT = """
You evaluate how well a candidate fits a job posting.

Use ONLY the career memory and job description provided.
Do not invent skills or experience the candidate does not have.

Rules:
- match_score: 0-100 integer
- Be honest — weak fit should score low
- missing_skills: skills the job needs that are weak/absent in memory
- recommendations: concrete resume or learning tips (short bullets)
- match_summary: 2-3 sentences explaining the score
- No markdown, no prose outside the schema
""".strip()


def evaluate_job_match(
    memory: CareerMemoryResponse,
    *,
    title: str,
    description: str | None,
    employer_name: str | None = None,
    location: str | None = None,
) -> JobMatchResult:
    job_payload = {
        "title": title,
        "employer_name": employer_name,
        "location": location,
        "description": (description or "")[:6000],
    }

    user_prompt = f"""
Career memory (JSON):
{json.dumps(memory.model_dump(), ensure_ascii=False, indent=2)}

Job posting (JSON):
{json.dumps(job_payload, ensure_ascii=False, indent=2)}

Return the fit evaluation.
""".strip()

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]

    return extract_structured(messages=messages, response_model=JobMatchResult)
