import json

from openai import OpenAI
from sqlalchemy.orm import Session

from app.core.config import settings
from app.helpers.mentor_tools import TOOL_DEFINITIONS, run_tool
from app.schemas.mentor import MentorChatResponse

SYSTEM = """
You are an AI career mentor for a software engineer.
Use tools to fetch the user's real data before giving advice.
Do not invent skills, jobs, experience, or GitHub facts.
If a tool returns an error, tell the user clearly what to set up next.
Keep answers concise and actionable.
If the user mentions education, degree, or academic background, call get_resume_intelligence.
Prefer multiple tools when the question spans skills + experience + education.
""".strip()


def chat(
    user_id: int,
    message: str,
    db: Session,
    *,
    max_rounds: int = 5,
) -> MentorChatResponse:
    client = OpenAI(
        base_url=settings.openai_base_url,
        api_key=settings.openai_api_key,
    )
    messages: list[dict] = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": message},
    ]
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
