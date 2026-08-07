import base64
import httpx
from fastapi import HTTPException, status

API_BASE = "https://api.github.com"
API_HEADERS_BASE = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}


def _auth_headers(access_token: str) -> dict[str, str]:
    return {
        **API_HEADERS_BASE,
        "Authorization": f"Bearer {access_token}",
    }


def _raise_github_error(response: httpx.Response, action: str) -> None:
    if response.status_code == 401:
        raise HTTPException(status_code=401, detail="GitHub unauthorized")
    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=f"GitHub {action} failed ({response.status_code}): {response.text[:500]}",
    )


def list_repos(access_token: str, *, per_page: int = 100) -> list[dict]:
    """
    GET /user/repos with page pagination.
    Returns full list of repo payloads from GitHub.
    """
    repos: list[dict] = []
    page = 1

    with httpx.Client(timeout=30.0) as client:
        while True:
            response = client.get(
                f"{API_BASE}/user/repos",
                headers=_auth_headers(access_token),
                params={
                    "per_page": per_page,
                    "page": page,
                    "sort": "updated",
                    "affiliation": "owner,collaborator,organization_member",
                },
            )
            if response.status_code == 401:
                raise HTTPException(status_code=401, detail="GitHub unauthorized")

            if response.status_code >= 400:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"GitHub repos fetch failed: {response.text}",
                )

            batch = response.json()
            if not batch:
                break

            repos.extend(batch)

            if len(batch) < per_page:
                break
            # uncomment this later
            # break
            page += 1

    return repos


def fetch_repo_languages(access_token: str, full_name: str) -> dict[str, int]:
    with httpx.Client(timeout=30.0) as client:
        response = client.get(
            f"{API_BASE}/repos/{full_name}/languages",
            headers=_auth_headers(access_token),
        )
        if response.status_code >= 400:
            _raise_github_error(response, f"languages for {full_name}")
        return response.json()


def fetch_repo_readme(access_token: str, full_name: str) -> str | None:
    """Returns decoded README markdown, or None if missing."""
    with httpx.Client(timeout=30.0) as client:
        response = client.get(
            f"{API_BASE}/repos/{full_name}/readme",
            headers=_auth_headers(access_token),
        )
        if response.status_code == 404:
            return None
        if response.status_code >= 400:
            _raise_github_error(response, f"readme for {full_name}")
        payload = response.json()
        content = payload.get("content")
        encoding = payload.get("encoding")
        if not content:
            return None
        if encoding == "base64":
            return base64.b64decode(content).decode("utf-8", errors="replace")
        return str(content)


def list_repo_commits(
    access_token: str,
    full_name: str,
    *,
    per_page: int = 100,
    max_pages: int = 1,
) -> list[dict]:
    commits: list[dict] = []
    page = 1
    with httpx.Client(timeout=30.0) as client:
        while page <= max_pages:
            response = client.get(
                f"{API_BASE}/repos/{full_name}/commits",
                headers=_auth_headers(access_token),
                params={"per_page": per_page, "page": page},
            )
            if response.status_code in {409, 404}:
                break
            if response.status_code >= 400:
                _raise_github_error(response, f"commits for {full_name}")
            batch = response.json()
            if not batch:
                break
            commits.extend(batch)
            if len(batch) < per_page:
                break
            page += 1
    return commits


def fetch_repo_file(access_token: str, full_name: str, path: str) -> str | None:
    """
    GET /repos/{full_name}/contents/{path}
    Returns decoded file text, or None if missing / not a file.
    """
    with httpx.Client(timeout=30.0) as client:
        response = client.get(
            f"{API_BASE}/repos/{full_name}/contents/{path}",
            headers=_auth_headers(access_token),
        )
        if response.status_code == 404:
            return None
        if response.status_code >= 400:
            _raise_github_error(response, f"file {path} in {full_name}")

        payload = response.json()
        # directory listing returns a list — we only want a single file
        if isinstance(payload, list):
            return None
        if payload.get("type") != "file":
            return None

        content = payload.get("content")
        if not content:
            return None

        encoding = payload.get("encoding")
        if encoding == "base64":
            return base64.b64decode(content).decode("utf-8", errors="replace")
        return str(content)
