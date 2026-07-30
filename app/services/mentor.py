import json

from fastapi import HTTPException, status
from openai import OpenAI
from sqlalchemy import select
from sqlalchemy.orm import Session
from datetime import datetime, timezone

from app.models.mentor import MentorMessage, MessageRole
from app.schemas.mentor import MessageResponse

from app.core.config import settings
from app.helpers.mentor_tools import TOOL_DEFINITIONS, run_tool
from app.models.mentor import MentorConversation
from app.schemas.mentor import (
    ConversationCreate,
    ConversationDetailResponse,
    ConversationResponse,
    MentorChatResponse,
)

SYSTEM = """
You are an AI career mentor for a software engineer.
Use tools to fetch the user's real data before giving advice.
Do not invent skills, jobs, experience, or GitHub facts.
If a tool returns an error, tell the user clearly what to set up next.
Keep answers concise and actionable.
If the user mentions education, degree, or academic background, call get_resume_intelligence.
If the user asks about projects, GitHub, open source, or portfolio strength, call list_github_repos (and get_github_readme when a specific repo matters).
Prefer multiple tools when the question spans skills + experience + education + projects.
""".strip()


def chat(
    user_id: int,
    message: str,
    db: Session,
    *,
    history: list[dict] | None = None,
    max_rounds: int = 5,
) -> MentorChatResponse:
    client = OpenAI(
        base_url=settings.openai_base_url,
        api_key=settings.openai_api_key,
    )
    messages: list[dict] = [
        {"role": "system", "content": SYSTEM},
    ]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": message})

    tools_used: list[str] = []

    for _ in range(max_rounds):
        resp = client.chat.completions.create(
            model=settings.openai_model,
            messages=messages,
            tools=TOOL_DEFINITIONS,
            tool_choice="auto",
        )
        msg = resp.choices[0].message
        messages.append(msg.model_dump(exclude_none=True))

        if not msg.tool_calls:
            return MentorChatResponse(
                reply=(msg.content or "").strip(),
                tools_used=tools_used,
            )

        for call in msg.tool_calls:
            name = call.function.name
            args = json.loads(call.function.arguments or "{}")
            tools_used.append(name)
            result = run_tool(name, user_id, db, args)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": result,
                }
            )

    return MentorChatResponse(
        reply="Tool-call limit reached. Try a more specific question.",
        tools_used=tools_used,
    )


def send_message(
    conversation_id: int,
    user_id: int,
    message: str,
    db: Session,
) -> MessageResponse:
    conv = db.scalar(
        select(MentorConversation).where(
            MentorConversation.id == conversation_id,
            MentorConversation.user_id == user_id,
        )
    )
    if not conv:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    # history for LLM
    history = [
        {"role": m.role.value, "content": m.content}
        for m in conv.messages  # ordered by model relationship
    ]

    user_msg = MentorMessage(
        conversation_id=conv.id,
        role=MessageRole.USER,
        content=message,
    )
    db.add(user_msg)
    db.flush()

    result = chat(user_id=user_id, message=message, db=db, history=history)

    assistant_msg = MentorMessage(
        conversation_id=conv.id,
        role=MessageRole.ASSISTANT,
        content=result.reply,
        tools_used=result.tools_used or None,
    )
    db.add(assistant_msg)
    conv.updated_at = datetime.now(timezone.utc)

    # optional: fset chat name on first message
    if conv.title in (None, "New chat") and message.strip():
        conv.title = message.strip()[:80]

    db.commit()
    db.refresh(assistant_msg)
    return MessageResponse.model_validate(assistant_msg)


def create_conversation(
    user_id: int, data: ConversationCreate, db: Session
) -> ConversationResponse:
    conv = MentorConversation(user_id=user_id, title=data.title or "New chat")
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return ConversationResponse.model_validate(conv)


def list_conversations(user_id: int, db: Session) -> list[ConversationResponse]:
    rows = db.scalars(
        select(MentorConversation)
        .where(MentorConversation.user_id == user_id)
        .order_by(MentorConversation.updated_at.desc())
    ).all()
    return [ConversationResponse.model_validate(r) for r in rows]


def get_conversation(
    conversation_id: int, user_id: int, db: Session
) -> ConversationDetailResponse:
    conv = db.scalar(
        select(MentorConversation).where(
            MentorConversation.id == conversation_id,
            MentorConversation.user_id == user_id,
        )
    )
    if not conv:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return ConversationDetailResponse.model_validate(conv)
