from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from starlette.status import HTTP_202_ACCEPTED

from app.auth.deps import get_current_user
from app.database.session import get_db
from app.helpers.queue import enqueue_proof_profile_rebuild
from app.schemas.background_job import BackgroundJobResponse
from app.services.background_job import KIND_PROOF_PROFILE_REBUILD, start_job
from app.services.proof_profile import (
    assert_resume_intelligence_for_rebuild,
    get_proof_profile_summary as get_proof_profile_summary_service,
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


@router.post("/rebuild", status_code=HTTP_202_ACCEPTED)
def rebuild_proof_profile(
    user=Depends(get_current_user), db: Session = Depends(get_db)
):
    assert_resume_intelligence_for_rebuild(user_id=user.id, db=db)
    job = start_job(
        db,
        user_id=user.id,
        kind=KIND_PROOF_PROFILE_REBUILD,
        enqueue=enqueue_proof_profile_rebuild,
    )
    return BackgroundJobResponse.model_validate(job)


@router.get("/skills/{slug}")
def get_proof_skill(
    slug: str,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_proof_skill_service(user_id=user.id, slug=slug, db=db)
