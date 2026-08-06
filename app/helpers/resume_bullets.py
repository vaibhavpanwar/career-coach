from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import AiFeatures
from app.helpers.ai import extract_structured
from app.models.skill import Skill
from app.models.user_skill import UserSkill
from app.prompts.prompts import RESUME_BULLETS, resume_bullets_user
from app.schemas.career_memory import CareerMemoryResponse
from app.schemas.user_job import ResumeBullet, ResumeBulletsResult

PROVABLE = frozenset({"proven", "attested", "hidden"})


def load_allowed_skill_slugs(user_id: int, db: Session) -> set[str]:
    rows = db.execute(
        select(Skill.slug, UserSkill.verdict)
        .join(UserSkill, UserSkill.skill_id == Skill.id)
        .where(UserSkill.user_id == user_id, UserSkill.verdict.in_(PROVABLE))
    ).all()
    return {slug for slug, _ in rows}


def validate_bullets(
    bullets: list[ResumeBullet],
    allowed: set[str],
) -> tuple[list[ResumeBullet], list[str]]:
    """Drop skill_tags not in allowed; keep bullet text. Track stripped tags."""
    stripped: list[str] = []
    cleaned: list[ResumeBullet] = []
    for b in bullets:
        ok = []
        for tag in b.skill_tags:
            key = tag.strip().lower()
            if key in allowed:
                ok.append(key)
            else:
                stripped.append(key)
        cleaned.append(ResumeBullet(text=b.text.strip(), skill_tags=ok))
    return cleaned, stripped


def generate_resume_bullets(
    *,
    memory: CareerMemoryResponse,
    user_id: int,
    title: str,
    description: str | None,
    employer_name: str | None,
    location: str | None,
    allowed_skills: list[str],
) -> ResumeBulletsResult:
    job_payload = {
        "title": title,
        "employer_name": employer_name,
        "location": location,
        "description": (description or "")[:6000],
    }
    messages = [
        {"role": "system", "content": RESUME_BULLETS.system},
        {
            "role": "user",
            "content": resume_bullets_user(memory, job_payload, allowed_skills),
        },
    ]
    return extract_structured(
        messages=messages,
        response_model=ResumeBulletsResult,
        prompt_version=RESUME_BULLETS.version,
        feature=AiFeatures.RESUME_BULLETS,
        user_id=user_id,
    )
