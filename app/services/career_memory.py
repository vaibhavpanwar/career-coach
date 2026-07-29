import json

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.helpers.ai import extract_structured
from app.models import CareerMemory, Profile, Resume
from app.schemas.career_memory import CareerMemoryFullResponse, CareerMemoryResponse
from app.services.github_repo import list_user_repos


def _profile_payload(profile: Profile) -> dict:
    return {
        "full_name": profile.full_name,
        "experience_years": profile.experience_years,
        "current_role": profile.current_role,
        "preferred_roles": profile.preferred_roles,
        "preferred_locations": profile.preferred_locations,
        "salary_expectation": profile.salary_expectation,
    }


def _repos_payload(repos: list) -> list[dict]:
    # keep payload small so local models stay in "extract" mode
    ranked = sorted(repos, key=lambda r: r.stars or 0, reverse=True)[:10]
    out: list[dict] = []
    for r in ranked:
        out.append(
            {
                "name": r.name,
                "full_name": r.full_name,
                "description": r.description,
                "language": r.language,
                "languages": r.languages,
                "stars": r.stars,
                "readme_excerpt": (r.readme_text or "")[:300] or None,
            }
        )
    return out


def build_career_memory(user_id: int, force: bool, db: Session) -> CareerMemoryResponse:
    profile = db.scalar(select(Profile).where(Profile.user_id == user_id))
    resume = db.scalar(select(Resume).where(Resume.user_id == user_id))

    if not resume or not resume.extracted_text or not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "Profile is incomplete for evaluation, please check uploaded "
                "resume and validate profile details"
            ),
        )

    career_mem = db.scalar(select(CareerMemory).where(CareerMemory.user_id == user_id))

    if not force and career_mem and career_mem.memory:
        return CareerMemoryResponse.model_validate(career_mem.memory)

    resume_payload = resume.intelligence or {"raw_text": resume.extracted_text}
    user_repos = list_user_repos(user_id=user_id, db=db, with_commits=False)

    sources = {
        "profile": _profile_payload(profile),
        "resume": resume_payload,
        "github_repos": _repos_payload(user_repos),
    }

    SYSTEM_PROMPT = """
        You are a data extraction engine that builds Career Memory by MERGING profile, resume, and GitHub data.
        You are NOT a career advisor.

        Rules:
        - Use ONLY facts present in the sources.
        - Merge duplicates (e.g. skill in resume + GitHub language).
        - strengths / weaknesses / goals / growth_areas: only if clearly supported; else empty list.
        - Do NOT invent employers, skills, or achievements.
        - Do NOT write markdown, recommendations, or explanations.
        - Return data matching the schema exactly.
        """.strip()

    USER_PROMPT = f"""
        Build career memory from these sources (JSON).
        Respond with structured data only. No prose.

        {json.dumps(sources, ensure_ascii=False, indent=2, default=str)}
        """.strip()

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": USER_PROMPT},
    ]

    try:
        result = extract_structured(
            messages=messages,
            response_model=CareerMemoryResponse,
        )

        if career_mem is None:
            career_mem = CareerMemory(user_id=user_id)
            db.add(career_mem)

        career_mem.memory = result.model_dump()
        career_mem.sources = {
            "profile": True,
            "resume_intelligence": bool(resume.intelligence),
            "github_repo_count": len(user_repos),
            "github_repos_used": len(sources["github_repos"]),
        }

        db.commit()
        db.refresh(career_mem)

        return result
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Something went wrong while building career memory: {e}",
        )


def get_career_memory(user_id: int, db: Session) -> CareerMemoryFullResponse:
    career_memory = db.scalar(
        select(CareerMemory).where(CareerMemory.user_id == user_id)
    )
    if not career_memory or not career_memory.memory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Career memory not ready yet",
        )
    return CareerMemoryFullResponse.model_validate(career_memory)
