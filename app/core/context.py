from contextvars import ContextVar
from uuid import uuid4

_request_id: ContextVar[str] = ContextVar("request_id", default="-")


def set_request_id(value: str | None = None) -> str:
    request_id = value[:32] or uuid4().hex[:16]
    _request_id.set(request_id)
    return request_id


def get_request_id() -> str:
    return _request_id.get()
