import logging

logger = logging.getLogger(__name__)

from fastapi import FastAPI

from app.core.config import settings
from app.core.logging import setup_logging

setup_logging()

app = FastAPI(title=settings.app_name)


@app.get("/health")
def health():
    logger.info("health check")
    return {"status": "ok"}
