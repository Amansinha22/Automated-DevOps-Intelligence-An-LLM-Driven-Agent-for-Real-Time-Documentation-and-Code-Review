import httpx
from app.config import get_settings


class GitHubClient:
    BASE_URL = "https://api.github.com"

    def __init__(self):
        settings = get_settings()
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if settings.github_token:
            headers["Authorization"] = f"Bearer {settings.github_token}"
        self.client = httpx.AsyncClient(base_url=self.BASE_URL, headers=headers, timeout=20)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        await self.client.aclose()

    async def _get(self, path: str, **kwargs):
        response = await self.client.get(path, **kwargs)
        response.raise_for_status()
        return response.json()

    async def pull_request_files(self, repo: str, number: int) -> list[dict]:
        limit = max(1, min(get_settings().max_changed_files, 100))
        output = []
        for page in range(1, (limit + 99) // 100 + 1):
            data = await self._get(f"/repos/{repo}/pulls/{number}/files", params={"per_page": 100, "page": page})
            output.extend(data)
            if len(output) >= limit or len(data) < 100:
                break
        return output[:limit]

    async def commit_details(self, repo: str, sha: str) -> dict:
        return await self._get(f"/repos/{repo}/commits/{sha}")

    async def publish_review(self, repo: str, number: int, body: str):
        response = await self.client.post(f"/repos/{repo}/issues/{number}/comments", json={"body": body})
        response.raise_for_status()
