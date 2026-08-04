from pathlib import Path

import yaml
from sqlalchemy import select

from app.database.session import SessionLocal
from app.models.skill import Skill, SkillAlias

SEED_PATH = Path(__file__).resolve().parents[1] / "data" / "skills_seed.yaml"


def normalize_alias(alias: str) -> str:
    return alias.strip().lower()


def seed() -> None:
    data = yaml.safe_load(SEED_PATH.read_text(encoding="utf-8"))
    skills = data.get("skills") or []

    created_skills = 0
    created_aliases = 0

    with SessionLocal() as db:
        for item in skills:
            slug = item["slug"].strip().lower()
            skill = db.scalar(select(Skill).where(Skill.slug == slug))
            if skill is None:
                skill = Skill(
                    slug=slug,
                    canonical_name=item["canonical_name"],
                    category=item["category"],
                )
                db.add(skill)
                db.flush()
                created_skills += 1
            else:
                skill.canonical_name = item["canonical_name"]
                skill.category = item["category"]

            seen: set[str] = set()

            for raw in item.get("aliases") or []:
                alias = normalize_alias(str(raw))
                if not alias or alias in seen:
                    continue
                seen.add(alias)

                exists = db.scalar(select(SkillAlias).where(SkillAlias.alias == alias))
                if exists:
                    continue
                db.add(
                    SkillAlias(
                        skill_id=skill.id,
                        alias=alias,
                        source="seed",
                    )
                )
                created_aliases += 1

        db.commit()

    print(f"skills created: {created_skills}")
    print(f"aliases created: {created_aliases}")


if __name__ == "__main__":
    seed()
