import logging
import sys

from app.core.config import settings
from app.core.context import get_request_id


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id()
        return True


def setup_logging() -> None:
    level = logging.DEBUG if settings.debug else logging.INFO

    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(RequestIdFilter())

    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(request_id)s | %(name)s | %(message)s",
        handlers=[handler],
        force=True,
    )
