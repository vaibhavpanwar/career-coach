from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.skill import Skill, SkillAlias


def resolve_alias(db: Session, raw: str) -> Skill | None:
    alias = raw.strip().lower()
    if not alias:
        return None
    row = db.scalar(select(SkillAlias).where(SkillAlias.alias == alias))
    if not row:
        return None
    return db.get(Skill, row.skill_id)
