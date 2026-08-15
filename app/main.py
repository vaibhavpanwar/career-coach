import logging

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse

from app.api.routes.proof_profile import router as proof_profile_router
from app.api.routes.auth import router as auth_router
from app.api.routes.profile import router as profile_router
from app.api.routes.resume import router as resume_router
from app.api.routes.github_oauth import router as github_router
from app.api.routes.github_repo import router as github_repo_router
from app.api.routes.career_memory import router as career_memory_router
from app.api.routes.user_job import router as user_job_router
from app.api.routes.mentor import router as mentor_router
from app.api.routes.background_job import router as background_job_router
from app.api.routes.admin import router as admin_router
from app.core.config import settings
from app.core.context import set_request_id
from app.core.errors import error_body, register_exception_handlers
from app.core.logging import setup_logging

logger = logging.getLogger(__name__)

setup_logging()

app = FastAPI(title=settings.app_name, redirect_slashes=False)


register_exception_handlers(app)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = set_request_id(request.headers.get("X-Request-ID"))
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("unhandled path=%s", request.url.path)
        response = JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_body(
                "INTERNAL_ERROR",
                "Something went wrong on our side.",
                retryable=True,
            ),
        )
    response.headers["X-Request-ID"] = request_id
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(resume_router)
app.include_router(github_router)
app.include_router(github_repo_router)
app.include_router(career_memory_router)
app.include_router(user_job_router)
app.include_router(mentor_router)
app.include_router(proof_profile_router)
app.include_router(background_job_router)
app.include_router(admin_router)


@app.get("/health")
def health():
    logger.info("health check")
    return {"status": "ok"}
