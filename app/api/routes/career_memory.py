from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import check_llm_budget
from app.auth.deps import get_current_user
from app.database.session import get_db
from app.schemas.career_memory import CareerMemoryFullResponse, CareerMemoryResponse
from app.services.career_memory import (
    get_career_memory as get_career_memory_service,
    build_career_memory as build_career_memory_service,
)

router = APIRouter(prefix="/career-memory", tags=["career-memory"])


@router.get("")
def get_career_memory(
    user=Depends(get_current_user), db: Session = Depends(get_db)
) -> CareerMemoryFullResponse:
    return get_career_memory_service(user_id=user.id, db=db)


@router.post("")
def build_career_memory(
    force: bool = Query(False),
    user=Depends(check_llm_budget),
    db: Session = Depends(get_db),
) -> CareerMemoryResponse:
    return build_career_memory_service(user_id=user.id, force=force, db=db)
