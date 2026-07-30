from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Profile, Resume, UserJob
from app.models.career_memory import CareerMemory
from app.schemas.career_memory import CareerMemoryResponse
from app.schemas.profile import ProfileResponse
from app.schemas.resume_ai import ResumeIntelligence
from app.schemas.user_job import UserJobResponse
import json
from typing import Any, Callable


def get_career_memory(user_id: int, db: Session) -> dict:
    """
    Tool: return the user's career memory as JSON-serializable dict.
    Soft-fail with {"error": ...} so the agent can explain to the user.
    """
    row = db.scalar(select(CareerMemory).where(CareerMemory.user_id == user_id))
    if not row or not row.memory:
        return {"error": "Career memory not ready. Ask the user to build it first."}

    memory = CareerMemoryResponse.model_validate(row.memory)
    return memory.model_dump()


def get_profile(user_id: int, db: Session) -> dict:
    row = db.scalar(select(Profile).where(Profile.user_id == user_id))
    if not row:
        return {"error": "Profile is not ready yet"}

    memory = ProfileResponse.model_validate(row)
    return memory.model_dump()


def get_resume_intelligence(user_id: int, db: Session) -> dict:

    row = db.scalar(select(Resume).where(Resume.user_id == user_id))
    if not row or not row.intelligence:
        return {
            "error": "Resume Intelligence not ready. Ask the user to build it first."
        }

    memory = ResumeIntelligence.model_validate(row.intelligence)
    return memory.model_dump()


def list_user_jobs(user_id: int, db: Session) -> dict:
    jobs = db.scalars(
        select(UserJob)
        .where(UserJob.user_id == user_id)
        .order_by(UserJob.updated_at.desc())
    ).all()
    return {
        "jobs": [
            UserJobResponse.model_validate(j).model_dump(mode="json") for j in jobs
        ]
    }


def get_user_job(user_id: int, db: Session, job_id: int) -> dict:
    job = db.scalar(
        select(UserJob).where(UserJob.id == job_id, UserJob.user_id == user_id)
    )
    if not job:
        return {"error": "Job does not exist"}
    return UserJobResponse.model_validate(job).model_dump(mode="json")


TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_career_memory",
            "description": "Get the user's career memory: skills, goals, strengths, weaknesses, recommended roles.",
            "parameters": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_profile",
            "description": "Get profile preferences: current role, experience years, preferred locations, salary.",
            "parameters": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_resume_intelligence",
            "description": "Get structured resume analysis extracted by AI.",
            "parameters": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_user_jobs",
            "description": "List the user's saved/pipeline jobs with status and match scores if evaluated.",
            "parameters": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_user_job",
            "description": "Get one saved job by its id, including evaluation fields if present.",
            "parameters": {
                "type": "object",
                "properties": {
                    "job_id": {
                        "type": "integer",
                        "description": "Internal user_jobs.id",
                    }
                },
                "required": ["job_id"],
                "additionalProperties": False,
            },
        },
    },
]


TOOL_HANDLERS: dict[str, Callable[..., dict]] = {
    "get_career_memory": lambda user_id, db, **_: get_career_memory(user_id, db),
    "get_profile": lambda user_id, db, **_: get_profile(user_id, db),
    "get_resume_intelligence": lambda user_id, db, **_: get_resume_intelligence(
        user_id, db
    ),
    "list_user_jobs": lambda user_id, db, **_: list_user_jobs(user_id, db),
    "get_user_job": lambda user_id, db, job_id, **_: get_user_job(
        user_id, db, int(job_id)
    ),
}


def run_tool(
    name: str, user_id: int, db: Session, arguments: dict | None = None
) -> str:
    """Execute a tool by name; return JSON string for the LLM."""
    handler = TOOL_HANDLERS.get(name)
    if not handler:
        return json.dumps({"error": f"Unknown tool: {name}"})
    try:
        result = handler(user_id, db, **(arguments or {}))
        return json.dumps(result, default=str)
    except Exception as e:
        return json.dumps({"error": str(e)})
