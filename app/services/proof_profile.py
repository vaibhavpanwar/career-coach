from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.helpers.resume_skills import extract_career_skill_evidence
from app.helpers.skill_resolve import resolve_alias
from app.models import GithubConnection, GithubRepo, Resume, Skill
from app.models.user_skill import RepoSkill, UserSkill
from app.schemas.proof_profile import (
    ProofProfileResponse,
    ProofProfileSummary,
    ProofSkillItem,
)


def _verdict(
    *,
    claimed: bool,
    evidence_repos: int,
    career_hits: int,
    max_weight: Decimal,
) -> str:
    if evidence_repos > 0:
        if claimed:
            return "proven"
        return "hidden"
    if career_hits > 0:
        return "attested"
    if claimed:
        return "unproven"
    if max_weight and max_weight < Decimal("0.400"):
        return "weak"
    return "unproven"


def assert_resume_intelligence_for_rebuild(user_id: int, db: Session) -> None:
    resume = db.scalar(select(Resume).where(Resume.user_id == user_id))
    if not resume or not resume.intelligence:
        raise AppError(
            "Resume intelligence not ready. Upload a resume and run analyze first.",
            code="RESUME_INTELLIGENCE_NOT_READY",
            status_code=status.HTTP_409_CONFLICT,
            details={"hint": "POST /resume/analyze"},
        )


def rebuild_proof_profile(user_id: int, db: Session) -> dict:
    assert_resume_intelligence_for_rebuild(user_id, db)
    resume = db.scalar(select(Resume).where(Resume.user_id == user_id))
    claimed_ids: set[int] = set()
    if resume and resume.intelligence:
        for item in resume.intelligence.get("skills") or []:
            name = item.get("name") if isinstance(item, dict) else None
            if not name:
                continue
            skill = resolve_alias(db, name)
            if skill:
                claimed_ids.add(skill.id)

    career_by_skill = extract_career_skill_evidence(
        db, resume.intelligence if resume else None
    )

    repos = db.scalars(select(GithubRepo).where(GithubRepo.user_id == user_id)).all()
    repo_by_id = {r.id: r for r in repos}
    repo_ids = list(repo_by_id.keys())

    evidence_by_skill: dict[int, list[RepoSkill]] = {}

    if repo_ids:
        rows = db.scalars(
            select(RepoSkill).where(RepoSkill.repo_id.in_(repo_ids))
        ).all()
        for row in rows:
            repo = repo_by_id.get(row.repo_id)
            if repo is None or repo.is_fork:
                continue
            evidence_by_skill.setdefault(row.skill_id, []).append(row)

    skill_ids = (
        claimed_ids | set(evidence_by_skill.keys()) | set(career_by_skill.keys())
    )
    now = datetime.now(timezone.utc)

    for skill_id in skill_ids:
        rows = evidence_by_skill.get(skill_id, [])
        career_rows = career_by_skill.get(skill_id, [])
        # for one repo mumtiple repo skills with same skill can be constructed like js from readme, package.json and menfist etc
        repo_count = len({r.repo_id for r in rows})
        code_bytes = sum(int((r.detail or {}).get("bytes") or 0) for r in rows)
        max_weight = max(
            [r.weight for r in rows] + [Decimal(str(c["weight"])) for c in career_rows],
            default=Decimal("0"),
        )
        claimed = skill_id in claimed_ids

        verdict = _verdict(
            claimed=claimed,
            evidence_repos=repo_count,
            career_hits=len(career_rows),
            max_weight=max_weight,
        )

        us = db.scalar(
            select(UserSkill).where(
                UserSkill.user_id == user_id,
                UserSkill.skill_id == skill_id,
            )
        )
        if us is None:
            us = UserSkill(user_id=user_id, skill_id=skill_id)
            db.add(us)

        us.resume_claimed = claimed
        us.evidence_repo_count = repo_count
        us.evidence_code_bytes = code_bytes
        us.verdict = verdict
        us.confidence = max_weight if (rows or career_rows) else Decimal("0.100")

        github_evidence = [
            {
                "repo_id": r.repo_id,
                "full_name": (
                    repo_by_id[r.repo_id].full_name if r.repo_id in repo_by_id else None
                ),
                "html_url": (
                    repo_by_id[r.repo_id].html_url if r.repo_id in repo_by_id else None
                ),
                "source": r.source,
                "weight": float(r.weight),
                "detail": r.detail,
            }
            for r in rows
        ]
        us.evidence = github_evidence + career_rows
        us.computed_at = now

    db.commit()
    return {
        "skills": len(skill_ids),
        "claimed": len(claimed_ids),
        "with_evidence": len(evidence_by_skill),
        "with_career_evidence": len(career_by_skill),
    }


def get_proof_profile(user_id: int, db: Session) -> ProofProfileResponse:
    rows = db.execute(
        select(UserSkill, Skill)
        .join(Skill, Skill.id == UserSkill.skill_id)
        .where(UserSkill.user_id == user_id)
        .order_by(UserSkill.verdict, Skill.slug)
    ).all()
    skills: list[ProofSkillItem] = []
    counts: dict[str, int] = {
        "proven": 0,
        "hidden": 0,
        "unproven": 0,
        "weak": 0,
        "attested": 0,
    }

    for user_skill, skill in rows:
        verdict = user_skill.verdict
        skills.append(
            ProofSkillItem(
                slug=skill.slug,
                canonical_name=skill.canonical_name,
                category=skill.category,
                resume_claimed=user_skill.resume_claimed,
                evidence_repo_count=user_skill.evidence_repo_count,
                evidence_code_bytes=user_skill.evidence_code_bytes,
                verdict=verdict,
                confidence=user_skill.confidence,
                evidence=user_skill.evidence or [],
                computed_at=user_skill.computed_at,
            )
        )
        counts[verdict] = counts.get(verdict, 0) + 1

    return ProofProfileResponse(skills=skills, counts=counts)


def get_proof_profile_summary(user_id: int, db: Session) -> ProofProfileSummary:
    profile = get_proof_profile(user_id, db)
    has_github = (
        db.scalar(
            select(GithubConnection.id).where(GithubConnection.user_id == user_id)
        )
        is not None
    )
    has_resume_intel = (
        db.scalar(
            select(Resume.id).where(
                Resume.user_id == user_id,
                Resume.intelligence.is_not(None),
            )
        )
        is not None
    )
    c = profile.counts
    return ProofProfileSummary(
        proven=c.get("proven", 0),
        hidden=c.get("hidden", 0),
        unproven=c.get("unproven", 0),
        weak=c.get("weak", 0),
        attested=c.get("attested", 0),
        total=len(profile.skills),
        evidence_available=has_github or has_resume_intel,
    )


def get_proof_skill(user_id: int, slug: str, db: Session) -> ProofSkillItem:
    row = db.execute(
        select(UserSkill, Skill)
        .join(Skill, Skill.id == UserSkill.skill_id)
        .where(
            UserSkill.user_id == user_id,
            Skill.slug == slug.strip().lower(),
        )
    ).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Skill '{slug}' not in proof profile",
        )
    user_skill, skill = row
    return ProofSkillItem(
        slug=skill.slug,
        canonical_name=skill.canonical_name,
        category=skill.category,
        resume_claimed=user_skill.resume_claimed,
        evidence_repo_count=user_skill.evidence_repo_count,
        evidence_code_bytes=user_skill.evidence_code_bytes,
        verdict=user_skill.verdict,
        confidence=user_skill.confidence,
        evidence=user_skill.evidence or [],
        computed_at=user_skill.computed_at,
    )
