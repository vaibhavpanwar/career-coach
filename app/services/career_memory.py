from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.helpers.ai import extract_structured
from app.models import Profile, Resume, CareerMemory, GithubRepo
from app.schemas.career_memory import CareerMemoryResponse
from app.services.github_repo import list_user_repos
import json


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
    out = []
    for r in repos:
        # r is GithubRepoResponse
        out.append(
            {
                "name": r.name,
                "full_name": r.full_name,
                "description": r.description,
                "language": r.language,
                "languages": r.languages,
                "stars": r.stars,
                "readme_excerpt": (r.readme_text or "")[:1500] or None,
            }
        )
    return out


def build_career_memory(user_id: int, force: bool, db: Session) -> CareerMemoryResponse:
    profile = db.scalar(select(Profile).where(Profile.user_id == user_id))

    resume = db.scalar(select(Resume).where(Resume.user_id == user_id))

    if not resume or not resume.extracted_text or not profile:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            detail="Profile is incomplete for evaluation, please check uploaded resume and validate profile details",
        )

    career_mem_exists = db.scalar(
        select(CareerMemory).where(CareerMemory.user_id == user_id)
    )

    if not force and career_mem_exists:
        return CareerMemoryResponse.model_validate(career_mem_exists.memory)

    resume_payload = resume.intelligence or {"raw_text": resume.extracted_text}
    user_repos = list_user_repos(user_id=user_id, db=db, with_commits=False)

    sources = {
        "profile": _profile_payload(profile),
        "resume": resume_payload,
        "github_repos": _repos_payload(user_repos),
    }

    SYSTEM_PROMPT = """
    You are building a Career Memory by MERGING profile, resume, and GitHub data.
    Rules:
    - Use only facts present in the sources.
    - Merge duplicates (e.g. skill in resume + GitHub language).
    - strengths/weaknesses/goals: only if clearly supported; else empty list.
    - Do not invent employers, skills, or achievements.
    - Return data matching the schema exactly.
    """.strip()

    USER_PROMPT = f"""
    Build career memory from these sources (JSON):
    {json.dumps(sources, ensure_ascii=False, indent=2, default=str)}
    """.strip()

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": USER_PROMPT},
    ]

    try:
        res = extract_structured(messages=messages, response_model=CareerMemoryResponse)
        if not career_mem_exists:
            career_mem_exists = CareerMemory(user_id=user_id)

        career_mem_exists.memory = res.model_dump()
        career_mem_exists.sources = {
            "profile": True,
            "resume_intelligence": bool(resume.intelligence),
            "github_repo_count": len(user_repos),
        }
        db.add(career_mem_exists)
        db.commit()
        db.refresh(career_mem_exists)

        return career_mem_exists.memory
    except Exception as e:
        db.rollback()

        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(f"Something went wrong while analyzing resume: {e}"),
        )


def get_career_memory(user_id: int, db: Session):

    career_memory = db.scalar(
        select(CareerMemory).where(CareerMemory.user_id == user_id)
    )

    if not career_memory:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail="Career memory not ready yet"
        )
    return CareerMemoryResponse.model_validate(career_memory.memory)
