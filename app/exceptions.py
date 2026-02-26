from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class RepoNotFoundError(Exception):
    def __init__(self, message: str = "Repository not found or is private"):
        self.message = message


class RateLimitError(Exception):
    def __init__(
        self,
        message: str = "GitHub API rate limit exceeded. Provide a GITHUB_TOKEN for higher limits.",
    ):
        self.message = message


class EmptyRepoError(Exception):
    def __init__(self, message: str = "Repository is empty"):
        self.message = message


class InvalidURLError(Exception):
    def __init__(
        self,
        message: str = "Invalid GitHub URL. Expected: https://github.com/owner/repo",
    ):
        self.message = message


class LLMError(Exception):
    def __init__(self, message: str = "LLM service unavailable"):
        self.message = message


class GitHubConnectionError(Exception):
    def __init__(self, message: str = "Failed to connect to GitHub"):
        self.message = message


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        messages = []
        for err in exc.errors():
            field = ".".join(str(loc) for loc in err["loc"] if loc != "body")
            messages.append(f"{field}: {err['msg']}" if field else err["msg"])
        return JSONResponse(
            status_code=422,
            content={"status": "error", "message": "; ".join(messages)},
        )

    @app.exception_handler(InvalidURLError)
    async def invalid_url_handler(request: Request, exc: InvalidURLError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"status": "error", "message": exc.message})

    @app.exception_handler(RepoNotFoundError)
    async def repo_not_found_handler(request: Request, exc: RepoNotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"status": "error", "message": exc.message})

    @app.exception_handler(EmptyRepoError)
    async def empty_repo_handler(request: Request, exc: EmptyRepoError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"status": "error", "message": exc.message})

    @app.exception_handler(RateLimitError)
    async def rate_limit_handler(request: Request, exc: RateLimitError) -> JSONResponse:
        return JSONResponse(status_code=429, content={"status": "error", "message": exc.message})

    @app.exception_handler(GitHubConnectionError)
    async def github_connection_handler(request: Request, exc: GitHubConnectionError) -> JSONResponse:
        return JSONResponse(status_code=502, content={"status": "error", "message": exc.message})

    @app.exception_handler(LLMError)
    async def llm_error_handler(request: Request, exc: LLMError) -> JSONResponse:
        return JSONResponse(status_code=502, content={"status": "error", "message": exc.message})
