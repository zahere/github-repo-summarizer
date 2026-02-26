import json
import logging
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncGenerator

import httpx
from fastapi import FastAPI

from app.config import settings
from app.context_builder import build_context
from app.exceptions import register_exception_handlers
from app.file_filter import build_directory_tree, filter_and_prioritize
from app.github_client import (
    fetch_files_concurrently,
    get_default_branch,
    get_repo_tree,
    parse_github_url,
)
from app.llm_client import generate_summary
from app.models import SummarizeRequest, SummarizeResponse

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

OUTPUTS_DIR = Path("outputs")
OUTPUTS_DIR.mkdir(exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("Starting up — initializing shared HTTP client")
    app.state.http_client = httpx.AsyncClient()
    yield
    logger.info("Shutting down — closing shared HTTP client")
    await app.state.http_client.aclose()


app = FastAPI(
    title="GitHub Repository Summarizer",
    description="Fetches a GitHub repository and generates an LLM-powered summary.",
    version="1.0.0",
    lifespan=lifespan,
)
register_exception_handlers(app)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/summarize", response_model=SummarizeResponse)
async def summarize(request: SummarizeRequest) -> SummarizeResponse:
    start = time.monotonic()
    repo_url = request.github_url
    logger.info("Summarize request for: %s", repo_url)

    # 1. Parse URL
    owner, repo = parse_github_url(repo_url)
    logger.info("Parsed repo: %s/%s", owner, repo)

    client = app.state.http_client

    # 2. Get default branch
    branch = await get_default_branch(client, owner, repo)
    logger.info("Default branch: %s", branch)

    # 3. Fetch repo tree
    tree_entries = await get_repo_tree(client, owner, repo, branch)
    logger.info("Tree entries: %d", len(tree_entries))

    # 4. Filter and prioritize files
    prioritized_paths = filter_and_prioritize(tree_entries)
    logger.info("Files to fetch: %d", len(prioritized_paths))

    # 5. Fetch file contents concurrently
    file_contents = await fetch_files_concurrently(
        client, owner, repo, branch, prioritized_paths
    )
    logger.info("Files fetched successfully: %d", len(file_contents))

    # 6. Build directory tree and context
    dir_tree = build_directory_tree(tree_entries)
    context = build_context(dir_tree, file_contents)
    logger.info("Context assembled: ~%d tokens", len(context) // 4)

    # 7. Call LLM
    result = await generate_summary(repo_url, context)

    elapsed = time.monotonic() - start
    logger.info("Summarize completed in %.1fs for %s/%s", elapsed, owner, repo)

    # 8. Save output
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"{owner}_{repo}_{timestamp}.json"
    output_path = OUTPUTS_DIR / filename
    output_data = {
        "github_url": repo_url,
        "owner": owner,
        "repo": repo,
        "timestamp": timestamp,
        "elapsed_seconds": round(elapsed, 1),
        "result": result.model_dump(),
    }
    output_path.write_text(json.dumps(output_data, indent=2, ensure_ascii=False))
    logger.info("Output saved to %s", output_path)

    return result
