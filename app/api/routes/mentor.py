from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.database.session import get_db
from app.schemas.mentor import MentorChatRequest, MentorChatResponse
from app.services.mentor import chat as mentor_chat_service

router = APIRouter(prefix="/mentor", tags=["mentor"])


@router.post("/chat")
def mentor_chat_route(
    data: MentorChatRequest,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MentorChatResponse:
    return mentor_chat_service(user_id=user.id, message=data.message, db=db)
