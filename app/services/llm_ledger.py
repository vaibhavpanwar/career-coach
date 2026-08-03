import logging
from typing import Any

from fastapi.encoders import jsonable_encoder

from app.core.context import get_request_id
from app.database.session import SessionLocal
from app.helpers.pricing import estimate_cost
from app.models.llm_call import LLMCall, LLMCallPayload, LLMCallStatus

logger = logging.getLogger(__name__)

_MAX_PAYLOAD_CHARS = 200_000


def _capped(value: Any) -> Any:
    encoded = jsonable_encoder(value)
    if len(str(encoded)) > _MAX_PAYLOAD_CHARS:
        return {"truncated": True}
    return encoded


def record_llm_call(
    *,
    feature: str,
    model: str,
    prompt_version: str | None,
    user_id: int | None,
    messages: list[dict[str, Any]],
    response: Any | None = None,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
    latency_ms: int | None = None,
    error: Exception | None = None,
) -> None:
    try:
        with SessionLocal() as db:
            call = LLMCall(
                user_id=user_id,
                request_id=get_request_id()[:32],
                feature=feature,
                prompt_version=prompt_version,
                model=model,
                status=LLMCallStatus.ERROR if error else LLMCallStatus.OK,
                error_code=type(error).__name__ if error else None,
                error_message=str(error)[:2000] if error else None,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                cost_usd=estimate_cost(model, prompt_tokens, completion_tokens),
                latency_ms=latency_ms,
            )
            call.payload = LLMCallPayload(
                messages=_capped(messages),
                response=_capped(response) if response is not None else None,
            )
            db.add(call)
            db.commit()
    except Exception:
        logger.exception("llm ledger write failed feature=%s", feature)
