from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel


class ProofSkillItem(BaseModel):
    slug: str
    canonical_name: str
    category: str
    resume_claimed: bool
    evidence_repo_count: int
    evidence_code_bytes: int
    verdict: str
    confidence: Decimal
    evidence: list[Any]
    computed_at: datetime


class ProofProfileResponse(BaseModel):
    skills: list[ProofSkillItem]
    counts: dict[str, int]


class ProofProfileSummary(BaseModel):
    proven: int
    hidden: int
    unproven: int
    weak: int
    attested: int = 0
    total: int
    evidence_available: bool
