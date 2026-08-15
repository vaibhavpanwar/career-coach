from fastapi import APIRouter

from app.api.routes.admin.auth import router as auth_router
from app.api.routes.admin.monitoring import router as monitoring_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(monitoring_router)
