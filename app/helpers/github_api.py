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
            if response.status_code >= 400:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"GitHub repos fetch failed: {response.text}",
                )

            batch = response.json()
            if not batch:
                break

            repos.extend(batch)

            # last page: GitHub returns fewer than per_page
            if len(batch) < per_page:
                break

            page += 1

    return repos
