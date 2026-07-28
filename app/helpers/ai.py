from typing import Any

import instructor
from openai import OpenAI

from app.core.config import settings


def get_instructor_client(
    *,
    base_url: str | None = None,
    api_key: str | None = None,
):
    return instructor.from_openai(
        OpenAI(
            base_url=base_url or settings.openai_base_url,
            api_key=api_key or settings.openai_api_key,
        ),
        mode=instructor.Mode.JSON,
    )


def extract_structured(
    messages: list[dict[str, Any]],
    response_model: type,
    *,
    temperature: float = 0,
    thinking: str = "none",
    model: str | None = None,
    client=None,
):
    if client is None:
        client = get_instructor_client()

    return client.chat.completions.create(
        model=model or settings.openai_model,
        messages=messages,
        temperature=temperature,
        response_model=response_model,
        extra_body={"reasoning_effort": thinking},
    )
