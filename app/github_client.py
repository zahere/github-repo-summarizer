import asyncio
import logging
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from app.config import settings
from app.exceptions import (
    EmptyRepoError,
    GitHubConnectionError,
    InvalidURLError,
    RateLimitError,
    RepoNotFoundError,
)

logger = logging.getLogger(__name__)

GITHUB_API_TIMEOUT = 10.0
RAW_CONTENT_TIMEOUT = 30.0
CONCURRENCY_LIMIT = 10


@dataclass
class TreeEntry:
    path: str
    type: str  # "blob" or "tree"
    size: int | None = None


def parse_github_url(url: str) -> tuple[str, str]:
    """Extract owner and repo name from a GitHub URL."""
    url = url.strip().rstrip("/")
    url = url.split("?")[0].split("#")[0]
    if url.endswith(".git"):
        url = url[:-4]

    parsed = urlparse(url)
    if parsed.hostname not in ("github.com", "www.github.com"):
        raise InvalidURLError()

    parts = parsed.path.strip("/").split("/")
    if len(parts) < 2:
        raise InvalidURLError()

    owner, repo = parts[0], parts[1]
    if not owner or not repo:
        raise InvalidURLError()

    return owner, repo


def _build_headers() -> dict[str, str]:
    headers: dict[str, str] = {"Accept": "application/vnd.github.v3+json"}
    if settings.GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {settings.GITHUB_TOKEN}"
    return headers


async def get_default_branch(client: httpx.AsyncClient, owner: str, repo: str) -> str:
    """Fetch the default branch name for a repository."""
    url = f"https://api.github.com/repos/{owner}/{repo}"
    try:
        resp = await client.get(url, headers=_build_headers(), timeout=GITHUB_API_TIMEOUT)
    except (httpx.ConnectError, httpx.TimeoutException) as exc:
        logger.error("Failed to connect to GitHub API: %s", exc)
        raise GitHubConnectionError() from exc

    if resp.status_code == 404:
        raise RepoNotFoundError()
    if resp.status_code == 403 and "rate limit" in resp.text.lower():
        raise RateLimitError()
    if resp.status_code == 401:
        raise RepoNotFoundError("Repository not found or is private")
    resp.raise_for_status()

    data = resp.json()
    return data["default_branch"]


async def get_repo_tree(
    client: httpx.AsyncClient, owner: str, repo: str, branch: str
) -> list[TreeEntry]:
    """Fetch the full recursive tree for a repository branch."""
    url = f"https://api.github.com/repos/{owner}/{repo}/git/trees/{branch}?recursive=1"
    try:
        resp = await client.get(url, headers=_build_headers(), timeout=GITHUB_API_TIMEOUT)
    except (httpx.ConnectError, httpx.TimeoutException) as exc:
        logger.error("Failed to fetch repo tree: %s", exc)
        raise GitHubConnectionError() from exc

    if resp.status_code == 404:
        raise RepoNotFoundError()
    if resp.status_code == 403 and "rate limit" in resp.text.lower():
        raise RateLimitError()
    resp.raise_for_status()

    data = resp.json()
    tree = data.get("tree", [])
    if not tree:
        raise EmptyRepoError()
    if data.get("truncated"):
        logger.warning("GitHub returned a truncated tree for %s/%s — only partial file list available", owner, repo)

    entries: list[TreeEntry] = []
    for item in tree:
        entries.append(
            TreeEntry(
                path=item["path"],
                type=item["type"],
                size=item.get("size"),
            )
        )
    return entries


def _is_binary(content: bytes) -> bool:
    """Check if content appears to be binary by looking for null bytes."""
    return b"\x00" in content[:512]


async def fetch_file_content(
    client: httpx.AsyncClient,
    owner: str,
    repo: str,
    path: str,
    branch: str,
    semaphore: asyncio.Semaphore,
) -> tuple[str, str | None]:
    """Fetch raw file content from GitHub. Returns (path, content_or_None)."""
    url = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}"
    async with semaphore:
        try:
            resp = await client.get(url, headers=_build_headers(), timeout=RAW_CONTENT_TIMEOUT)
            if resp.status_code != 200:
                logger.warning("Failed to fetch %s: HTTP %d", path, resp.status_code)
                return path, None

            if _is_binary(resp.content):
                logger.debug("Skipping binary file: %s", path)
                return path, None

            return path, resp.text
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            logger.warning("Timeout/connection error fetching %s: %s", path, exc)
            return path, None
        except Exception as exc:
            logger.warning("Unexpected error fetching %s: %s", path, exc)
            return path, None


async def fetch_files_concurrently(
    client: httpx.AsyncClient,
    owner: str,
    repo: str,
    branch: str,
    paths: list[str],
) -> dict[str, str]:
    """Fetch multiple files concurrently with a semaphore limit."""
    semaphore = asyncio.Semaphore(CONCURRENCY_LIMIT)
    tasks = [
        fetch_file_content(client, owner, repo, path, branch, semaphore)
        for path in paths
    ]
    results = await asyncio.gather(*tasks)
    return {path: content for path, content in results if content is not None}
