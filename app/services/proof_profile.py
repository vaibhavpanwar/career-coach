from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.helpers.skill_resolve import resolve_alias
from app.models import GithubConnection, GithubRepo, Resume, Skill
from app.models.user_skill import RepoSkill, UserSkill
from app.schemas.proof_profile import (
    ProofProfileResponse,
    ProofProfileSummary,
    ProofSkillItem,
)


def _verdict(*, claimed: bool, evidence_repos: int, max_weight: Decimal) -> str:
    if claimed and evidence_repos > 0:
        return "proven"
    if (not claimed) and evidence_repos > 0:
        return "hidden"
    if claimed and evidence_repos == 0:
        return "unproven"
    if evidence_repos > 0 and max_weight < Decimal("0.400"):
        return "weak"
    return "unproven"


def rebuild_proof_profile(user_id: int, db: Session) -> dict:
    # 1) resume claims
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

    skill_ids = claimed_ids | set(evidence_by_skill.keys())
    now = datetime.now(timezone.utc)

    for skill_id in skill_ids:
        rows = evidence_by_skill.get(skill_id, [])
        # for one repo mumtiple repo skills with same skill can be constructed like js from readme, package.json and menfist etc
        repo_count = len({r.repo_id for r in rows})
        code_bytes = sum(int((r.detail or {}).get("bytes") or 0) for r in rows)
        max_weight = max((r.weight for r in rows), default=Decimal("0"))
        claimed = skill_id in claimed_ids

        verdict = _verdict(
            claimed=claimed,
            evidence_repos=repo_count,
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
        us.confidence = max_weight if rows else Decimal("0.100")
        us.evidence = [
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
        us.computed_at = now

    db.commit()
    return {
        "skills": len(skill_ids),
        "claimed": len(claimed_ids),
        "with_evidence": len(evidence_by_skill),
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
    c = profile.counts
    return ProofProfileSummary(
        proven=c.get("proven", 0),
        hidden=c.get("hidden", 0),
        unproven=c.get("unproven", 0),
        weak=c.get("weak", 0),
        total=len(profile.skills),
        evidence_available=has_github,
    )
