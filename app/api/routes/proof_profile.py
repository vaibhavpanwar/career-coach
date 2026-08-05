from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.database.session import get_db
from app.services.proof_profile import (
    get_proof_profile_summary as get_proof_profile_summary_service,
    rebuild_proof_profile as rebuild_proof_profile_service,
    get_proof_profile as get_proof_profile_service,
    get_proof_skill as get_proof_skill_service,
)

router = APIRouter(prefix="/proof-profile", tags=["proof-profile"])


@router.get("")
def get_proof_profile(user=Depends(get_current_user), db: Session = Depends(get_db)):
    return get_proof_profile_service(user_id=user.id, db=db)


@router.get("/summary")
def get_proof_profile_summary(
    user=Depends(get_current_user), db: Session = Depends(get_db)
):
    return get_proof_profile_summary_service(user_id=user.id, db=db)


@router.post("/rebuild")
def rebuild_proof_profile(
    user=Depends(get_current_user), db: Session = Depends(get_db)
):
    return rebuild_proof_profile_service(user_id=user.id, db=db)


@router.get("/skills/{slug}")
def get_proof_skill(
    slug: str,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_proof_skill_service(user_id=user.id, slug=slug, db=db)
