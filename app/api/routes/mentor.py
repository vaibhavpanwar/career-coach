from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.database.session import get_db
from app.schemas.mentor import (
    ConversationCreate,
    ConversationDetailResponse,
    ConversationResponse,
    MentorChatRequest,
    MentorChatResponse,
    MessageResponse,
)
from app.services.mentor import (
    chat as mentor_chat_service,
    create_conversation as create_conversation_service,
    list_conversations as list_conversations_service,
    get_conversation as get_conversation_service,
    send_message as send_message_service,
)

router = APIRouter(prefix="/mentor", tags=["mentor"])


@router.post("/chat")
def mentor_chat_route(
    data: MentorChatRequest,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MentorChatResponse:
    return mentor_chat_service(user_id=user.id, message=data.message, db=db)


@router.post("/conversations")
def create_conversation(
    data: ConversationCreate,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationResponse:
    return create_conversation_service(user_id=user.id, data=data, db=db)


@router.get("/conversations")
def list_conversations(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConversationResponse]:
    return list_conversations_service(user_id=user.id, db=db)


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: int,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationDetailResponse:
    return get_conversation_service(
        user_id=user.id, conversation_id=conversation_id, db=db
    )


@router.post("/conversations/{conversation_id}/messages")
def send_message(
    conversation_id: int,
    data: MentorChatRequest,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    return send_message_service(
        conversation_id=conversation_id,
        user_id=user.id,
        message=data.message,
        db=db,
    )
