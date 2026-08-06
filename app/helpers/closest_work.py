from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.github_repo import GithubRepo
from app.models.skill import Skill, SkillAlias
from app.models.user_skill import RepoSkill
from app.schemas.user_job import ClosestWorkItem

SOURCE_WEIGHT = {
    "manifest": Decimal("1.0"),
    "language": Decimal("0.9"),
    "topics": Decimal("0.5"),
    "description": Decimal("0.4"),
}


def _resolve_skill_ids(slugs_or_names: list[str], db: Session) -> dict[str, Skill]:
    """Map missing_skills strings → Skill rows via slug / alias / canonical."""
    out: dict[str, Skill] = {}
    for raw in slugs_or_names:
        key = raw.strip().lower()
        if not key:
            continue
        skill = db.scalar(select(Skill).where(Skill.slug == key))
        if skill is None:
            skill = db.scalar(
                select(Skill).where(Skill.canonical_name.ilike(raw.strip()))
            )
        if skill is None:
            alias = db.scalar(select(SkillAlias).where(SkillAlias.alias == key))
            if alias:
                skill = db.get(Skill, alias.skill_id)
        if skill is not None:
            out[raw] = skill
    return out


def _effort(adjacency: str, score: float) -> str:
    if adjacency == "exact":
        return "weekend"
    if adjacency == "same_category" and score >= 0.5:
        return "1-2 weeks"
    if adjacency == "same_category":
        return "longer"
    return "unknown"


def find_closest_work(
    user_id: int,
    missing_skills: list[str],
    db: Session,
) -> list[ClosestWorkItem]:
    if not missing_skills:
        return []

    skill_map = _resolve_skill_ids(missing_skills, db)
    repos = db.scalars(
        select(GithubRepo).where(
            GithubRepo.user_id == user_id,
            GithubRepo.is_fork.is_(False),
        )
    ).all()
    if not repos:
        return [
            ClosestWorkItem(missing_skill=m, adjacency="none", effort="unknown")
            for m in missing_skills
        ]

    repo_ids = [r.id for r in repos]
    repo_by_id = {r.id: r for r in repos}

    # All skills on user's repos
    rows = db.execute(
        select(RepoSkill, Skill)
        .join(Skill, Skill.id == RepoSkill.skill_id)
        .where(RepoSkill.repo_id.in_(repo_ids))
    ).all()

    # repo_id -> list[(skill, weight)]
    by_repo: dict[int, list[tuple[Skill, Decimal]]] = defaultdict(list)
    for rs, skill in rows:
        w = rs.weight * SOURCE_WEIGHT.get(rs.source, Decimal("0.3"))
        by_repo[rs.repo_id].append((skill, w))

    results: list[ClosestWorkItem] = []
    for raw, target in skill_map.items():
        best: ClosestWorkItem | None = None

        for repo_id, skills in by_repo.items():
            exact = any(s.id == target.id for s, _ in skills)
            same_cat = [
                s
                for s, _ in skills
                if s.category == target.category and s.id != target.id
            ]
            if exact:
                score = float(sum(w for s, w in skills if s.id == target.id))
                item = ClosestWorkItem(
                    missing_skill=raw,
                    repo_id=repo_id,
                    full_name=repo_by_id[repo_id].full_name,
                    html_url=repo_by_id[repo_id].html_url,
                    adjacency="exact",
                    score=score,
                    effort=_effort("exact", score),
                    bridge_skills=[target.slug],
                )
            elif same_cat:
                score = float(
                    sum(w for s, w in skills if s.category == target.category)
                )
                item = ClosestWorkItem(
                    missing_skill=raw,
                    repo_id=repo_id,
                    full_name=repo_by_id[repo_id].full_name,
                    html_url=repo_by_id[repo_id].html_url,
                    adjacency="same_category",
                    score=score,
                    effort=_effort("same_category", score),
                    bridge_skills=[s.slug for s in same_cat[:3]],
                )
            else:
                continue

            if best is None or item.score > best.score:
                best = item

        results.append(
            best
            or ClosestWorkItem(missing_skill=raw, adjacency="none", effort="unknown")
        )

    # unresolved missing strings (not in skills registry)
    for raw in missing_skills:
        if raw not in skill_map:
            results.append(
                ClosestWorkItem(missing_skill=raw, adjacency="none", effort="unknown")
            )

    return results
