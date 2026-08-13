from app.core.constants import AiFeatures
from app.helpers.ai import extract_structured
from app.prompts.prompts import JOB_MATCH, job_match_user
from app.schemas.career_memory import CareerMemoryResponse
from app.schemas.user_job import JobMatchResult


def evaluate_job_match(
    memory: CareerMemoryResponse,
    user_id: int | None,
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

    messages = [
        {"role": "system", "content": JOB_MATCH.system},
        {"role": "user", "content": job_match_user(memory, job_payload)},
    ]

    return extract_structured(
        messages=messages,
        response_model=JobMatchResult,
        prompt_version=JOB_MATCH.version,
        feature=AiFeatures.EVALUATE_JOB,
        user_id=user_id,
    )
