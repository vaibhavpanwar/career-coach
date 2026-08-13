import time
from typing import Any

import instructor
from openai import OpenAI

from app.core.config import settings
from app.services.llm_ledger import record_llm_call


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
    feature: str,
    prompt_version: str | None = None,
    user_id: int | None = None,
    temperature: float = 0,
    thinking: str = "none",
    model: str | None = None,
    client=None,
):
    if client is None:
        client = get_instructor_client()

    model = model or settings.openai_model
    started = time.perf_counter()

    response = None
    completion = None
    error: Exception | None = None

    try:
        kwargs: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "response_model": response_model,
        }
        # Only some providers/models accept reasoning_effort (e.g. local thinking
        # models). Groq Llama rejects it entirely — omit when unused.
        if thinking and thinking != "none":
            kwargs["extra_body"] = {"reasoning_effort": thinking}

        response, completion = client.chat.completions.create_with_completion(**kwargs)
        return response
    except Exception as exc:
        error = exc
        raise
    finally:
        usage = getattr(completion, "usage", None)
        record_llm_call(
            feature=feature,
            model=model,
            prompt_version=prompt_version,
            user_id=user_id,
            messages=messages,
            response=response,
            prompt_tokens=getattr(usage, "prompt_tokens", None),
            completion_tokens=getattr(usage, "completion_tokens", None),
            latency_ms=int((time.perf_counter() - started) * 1000),
            error=error,
        )
