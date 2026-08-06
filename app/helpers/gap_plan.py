from app.core.constants import AiFeatures
from app.helpers.ai import extract_structured
from app.prompts.prompts import GAP_PLAN, gap_plan_user
from app.schemas.career_memory import CareerMemoryResponse
from app.schemas.user_job import ClosestWorkItem, GapPlanResult


def generate_gap_plan(
    *,
    memory: CareerMemoryResponse,
    user_id: int,
    title: str,
    description: str | None,
    employer_name: str | None,
    location: str | None,
    missing_skills: list[str],
    closest_work: list[ClosestWorkItem],
) -> GapPlanResult:
    job_payload = {
        "title": title,
        "employer_name": employer_name,
        "location": location,
        "description": (description or "")[:6000],
    }
    messages = [
        {"role": "system", "content": GAP_PLAN.system},
        {
            "role": "user",
            "content": gap_plan_user(
                memory, job_payload, missing_skills, closest_work
            ),
        },
    ]
    return extract_structured(
        messages=messages,
        response_model=GapPlanResult,
        prompt_version=GAP_PLAN.version,
        feature=AiFeatures.GAP_PLAN,
        user_id=user_id,
    )
