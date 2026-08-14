import json

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import check_llm_budget
from app.auth.deps import get_current_user
from app.database.session import get_db
from app.schemas.mentor import (
    ContextOptionsResponse,
    ContextRefType,
    ConversationCreate,
    ConversationDetailResponse,
    ConversationResponse,
    MentorChatRequest,
    MessageResponse,
)
from app.helpers.mentor_context import MAX_OPTIONS_PER_TYPE
from app.services.mentor import (
    create_conversation as create_conversation_service,
    get_context_options as get_context_options_service,
    list_conversations as list_conversations_service,
    get_conversation as get_conversation_service,
    send_message as send_message_service,
    send_message_stream as send_message_stream_service,
)

router = APIRouter(prefix="/mentor", tags=["mentor"])


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


@router.get("/context-options")
def context_options(
    type: ContextRefType | None = Query(
        default=None,
        description="Filter: github_repo | user_job | resume | career_memory",
    ),
    trigger: str | None = Query(
        default=None,
        description="What user typed after @: repo, job, resume, career, memory",
    ),
    q: str | None = Query(
        default=None,
        description="Search within options (repo name, job title, …)",
    ),
    limit: int = Query(default=MAX_OPTIONS_PER_TYPE, ge=1, le=MAX_OPTIONS_PER_TYPE),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ContextOptionsResponse:
    """
    Autocomplete for mentor @-mentions.

    - `@` alone → types menu (options empty)
    - `@repo` / `?trigger=repo` → repo options
    - `@repo fro` / `?trigger=repo&q=fro` → filtered repos
    """
    return get_context_options_service(
        user_id=user.id,
        db=db,
        type=type,
        trigger=trigger,
        q=q,
        limit=limit,
    )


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
    user=Depends(check_llm_budget),
    db: Session = Depends(get_db),
) -> MessageResponse:
    return send_message_service(
        conversation_id=conversation_id,
        user_id=user.id,
        message=data.message,
        context_refs=data.context_refs,
        db=db,
    )


@router.post("/conversations/{conversation_id}/messages/stream")
def send_message_stream(
    conversation_id: int,
    data: MentorChatRequest,
    user=Depends(check_llm_budget),
    db: Session = Depends(get_db),
):
    """
    SSE stream for mentor chat.

    Events: meta → (tool_start | tool_end | token)* → done | error
    CONVERSATION_BUSY raises HTTP 429 before the stream starts.
    """
    # Acquire lock + build iterator NOW (not inside StreamingResponse),
    # so busy / 404 surface as normal HTTP errors.
    events = send_message_stream_service(
        conversation_id=conversation_id,
        user_id=user.id,
        message=data.message,
        context_refs=data.context_refs,
        db=db,
    )

    def gen():
        for event, payload in events:
            yield _sse(event, payload)

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
