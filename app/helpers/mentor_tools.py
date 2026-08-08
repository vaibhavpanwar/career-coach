import json
from typing import Any, Callable

from sqlalchemy import select
from sqlalchemy.orm import Session
from enum import StrEnum

from app.models import Profile, Resume, UserJob
from app.models.career_memory import CareerMemory
from app.models.github_connection import GithubConnection
from app.models.github_repo import GithubRepo
from app.models.user_job import PIPELINE_STATUSES
from app.prompts.prompts import JOB_MATCH
from app.schemas.career_memory import CareerMemoryResponse
from app.schemas.profile import ProfileResponse
from app.schemas.resume_ai import ResumeIntelligence
from app.schemas.user_job import UserJobResponse

README_TOOL_MAX_CHARS = 4000


class ToolName(StrEnum):
    GET_CAREER_MEMORY = "get_career_memory"
    GET_PROFILE = "get_profile"
    GET_RESUME_INTELLIGENCE = "get_resume_intelligence"
    LIST_USER_JOBS = "list_user_jobs"
    GET_USER_JOB = "get_user_job"
    GET_GITHUB_CONNECTION = "get_github_connection"
    LIST_GITHUB_REPOS = "list_github_repos"
    GET_GITHUB_README = "get_github_readme"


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
        .where(
            UserJob.user_id == user_id,
            UserJob.status.in_(PIPELINE_STATUSES),
        )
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


def get_github_connection(user_id: int, db: Session) -> dict:
    row = db.scalar(select(GithubConnection).where(GithubConnection.user_id == user_id))
    if not row:
        return {
            "error": "GitHub is not connected. Ask the user to connect GitHub and sync repos."
        }
    return {
        "connected": True,
        "github_username": row.github_username,
        "github_avatar": row.github_avatar,
    }


def list_github_repos(user_id: int, db: Session, limit: int = 15) -> dict:
    connection = db.scalar(
        select(GithubConnection).where(GithubConnection.user_id == user_id)
    )
    if not connection:
        return {
            "error": "GitHub is not connected. Ask the user to connect GitHub and sync repos."
        }

    limit = max(1, min(int(limit or 15), 30))
    repos = db.scalars(
        select(GithubRepo)
        .where(GithubRepo.user_id == user_id)
        .order_by(GithubRepo.stars.desc(), GithubRepo.pushed_at.desc().nullslast())
        .limit(limit)
    ).all()
    if not repos:
        return {
            "error": "No GitHub repos synced yet. Ask the user to run GitHub sync.",
            "github_username": connection.github_username,
        }

    return {
        "github_username": connection.github_username,
        "repos": [
            {
                "id": r.id,
                "name": r.name,
                "full_name": r.full_name,
                "html_url": r.html_url,
                "description": r.description,
                "language": r.language,
                "languages": r.languages,
                "stars": r.stars,
                "forks": r.forks,
                "pushed_at": r.pushed_at.isoformat() if r.pushed_at else None,
                "has_readme": bool(r.readme_text),
            }
            for r in repos
        ],
    }


def get_github_readme(user_id: int, db: Session, repo_id: int) -> dict:
    repo = db.scalar(
        select(GithubRepo).where(
            GithubRepo.id == int(repo_id),
            GithubRepo.user_id == user_id,
        )
    )
    if not repo:
        return {"error": "GitHub repo not found for this user."}
    if not repo.readme_text:
        return {
            "error": "README not available for this repo.",
            "repo_id": repo.id,
            "full_name": repo.full_name,
        }

    text = repo.readme_text
    truncated = len(text) > README_TOOL_MAX_CHARS
    return {
        "repo_id": repo.id,
        "full_name": repo.full_name,
        "html_url": repo.html_url,
        "language": repo.language,
        "readme_truncated": truncated,
        "readme_text": text[:README_TOOL_MAX_CHARS],
    }


TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": ToolName.GET_CAREER_MEMORY,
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
            "name": ToolName.GET_PROFILE,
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
            "name": ToolName.GET_RESUME_INTELLIGENCE,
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
            "name": ToolName.LIST_USER_JOBS,
            "description": (
                "List the user's pipeline jobs (saved/applied/…). "
                "Excludes search recommendations until the user saves them."
            ),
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
            "name": ToolName.GET_USER_JOB,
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
    {
        "type": "function",
        "function": {
            "name": ToolName.GET_GITHUB_CONNECTION,
            "description": "Check if GitHub is connected and return the GitHub username.",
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
            "name": ToolName.LIST_GITHUB_REPOS,
            "description": (
                "List the user's synced GitHub repositories (name, languages, stars, description). "
                "Use before discussing GitHub projects. Use repo id with get_github_readme for details."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Max repos to return (default 15, max 30)",
                    }
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": ToolName.GET_GITHUB_README,
            "description": "Get README text for one synced GitHub repo by internal repo id from list_github_repos.",
            "parameters": {
                "type": "object",
                "properties": {
                    "repo_id": {
                        "type": "integer",
                        "description": "Internal github_repos.id from list_github_repos",
                    }
                },
                "required": ["repo_id"],
                "additionalProperties": False,
            },
        },
    },
]


TOOL_HANDLERS: dict[str, Callable[..., dict]] = {
    ToolName.GET_CAREER_MEMORY: lambda user_id, db, **_: get_career_memory(user_id, db),
    ToolName.GET_PROFILE: lambda user_id, db, **_: get_profile(user_id, db),
    ToolName.GET_RESUME_INTELLIGENCE: lambda user_id, db, **_: get_resume_intelligence(
        user_id, db
    ),
    ToolName.LIST_USER_JOBS: lambda user_id, db, **_: list_user_jobs(user_id, db),
    ToolName.GET_USER_JOB: lambda user_id, db, job_id, **_: get_user_job(
        user_id, db, int(job_id)
    ),
    ToolName.GET_GITHUB_CONNECTION: lambda user_id, db, **_: get_github_connection(
        user_id, db
    ),
    ToolName.LIST_GITHUB_REPOS: lambda user_id, db, limit=15, **_: list_github_repos(
        user_id, db, limit=limit
    ),
    ToolName.GET_GITHUB_README: lambda user_id, db, repo_id, **_: get_github_readme(
        user_id, db, int(repo_id)
    ),
}


def run_tool(
    name: str, user_id: int, db: Session, arguments: dict | None = None
) -> str:
    """Execute a tool by name; return JSON string for the LLM."""
    # Accept both enum and string for name for maximum compatibility
    tool_key = name
    if isinstance(tool_key, str):
        try:
            tool_key = ToolName(tool_key)
        except ValueError:
            return json.dumps({"error": f"Unknown tool: {name}"})

    handler = TOOL_HANDLERS.get(tool_key)
    if not handler:
        return json.dumps({"error": f"Unknown tool: {name}"})
    try:
        result = handler(user_id, db, **(arguments or {}))
        return json.dumps(result, default=str)
    except Exception as e:
        return json.dumps({"error": str(e)})
