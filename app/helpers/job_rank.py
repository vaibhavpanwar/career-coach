from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.skill import Skill, SkillAlias
from app.models.user_skill import UserSkill
from app.schemas.user_job import JSearchJob

VERDICT_WEIGHT: dict[str, Decimal] = {
    "proven": Decimal("1.000"),
    "attested": Decimal("0.800"),
    "hidden": Decimal("0.700"),
    "unproven": Decimal("0.350"),
    "weak": Decimal("0.200"),
}


@dataclass(frozen=True)
class RankedJob:
    job: JSearchJob
    overlap_score: Decimal
    matched_skill_ids: list[int]
    strong_skills: list[str]
    missing_skills: list[str]
    insufficient_description: bool


def _job_text(job: JSearchJob) -> str:
    return f"{job.job_title} {job.job_description or ''}".lower()


def _load_user_skill_index(
    user_id: int, db: Session
) -> tuple[dict[int, tuple[str, str, Decimal]], list[tuple[str, int]]]:
    """
    Returns:
      by_id: skill_id -> (slug, verdict, weight)
      needles: (alias_or_name, skill_id) sorted longest-first for matching
    """
    rows = db.execute(
        select(UserSkill, Skill)
        .join(Skill, Skill.id == UserSkill.skill_id)
        .where(UserSkill.user_id == user_id)
    ).all()

    if not rows:
        return {}, []

    by_id: dict[int, tuple[str, str, Decimal]] = {}
    skill_ids: list[int] = []
    for us, skill in rows:
        w = VERDICT_WEIGHT.get(us.verdict, Decimal("0.200"))
        by_id[skill.id] = (skill.slug, us.verdict, w)
        skill_ids.append(skill.id)

    aliases = db.scalars(
        select(SkillAlias).where(SkillAlias.skill_id.in_(skill_ids))
    ).all()

    needles: list[tuple[str, int]] = []
    for us, skill in rows:
        needles.append((skill.canonical_name.lower(), skill.id))
        needles.append((skill.slug.lower(), skill.id))
    for a in aliases:
        needles.append((a.alias.lower(), a.skill_id))

    needles.sort(key=lambda x: len(x[0]), reverse=True)
    return by_id, needles


def _match_skills(
    text: str,
    needles: list[tuple[str, int]],
) -> list[int]:
    matched: list[int] = []
    seen: set[int] = set()
    for needle, skill_id in needles:
        if len(needle) < 2 or skill_id in seen:
            continue
        if needle in text:
            seen.add(skill_id)
            matched.append(skill_id)
    return matched


def score_job(
    job: JSearchJob,
    by_id: dict[int, tuple[str, str, Decimal]],
    needles: list[tuple[str, int]],
) -> RankedJob:
    text = _job_text(job)
    thin = len(job.job_description or "") < 200

    if not by_id:
        return RankedJob(
            job=job,
            overlap_score=Decimal("0.0000"),
            matched_skill_ids=[],
            strong_skills=[],
            missing_skills=[],
            insufficient_description=thin,
        )

    matched_ids = _match_skills(text, needles)
    matched_weight = sum((by_id[sid][2] for sid in matched_ids), Decimal(0))
    total_weight = sum((w for _, _, w in by_id.values()), Decimal(0))

    if total_weight == 0:
        score = Decimal("0.0000")
    else:
        score = (matched_weight / total_weight).quantize(Decimal("0.0001"))

    strong: list[str] = []
    missing: list[str] = []
    for sid in matched_ids:
        slug, verdict, _ = by_id[sid]
        if verdict in ("proven", "attested", "hidden"):
            strong.append(slug)
        elif verdict in ("unproven", "weak"):
            missing.append(slug)

    return RankedJob(
        job=job,
        overlap_score=score,
        matched_skill_ids=matched_ids,
        strong_skills=strong,
        missing_skills=missing,
        insufficient_description=thin,
    )


def rank_jobs(
    jobs: list[JSearchJob],
    user_id: int,
    db: Session,
) -> list[RankedJob]:
    by_id, needles = _load_user_skill_index(user_id, db)
    ranked = [score_job(j, by_id, needles) for j in jobs]
    ranked.sort(key=lambda r: r.overlap_score, reverse=True)
    return ranked
