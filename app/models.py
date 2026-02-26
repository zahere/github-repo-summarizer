import re

from pydantic import BaseModel, field_validator


_GITHUB_URL_RE = re.compile(
    r"^https?://github\.com/[A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-]+(/.*)?$"
)


class SummarizeRequest(BaseModel):
    github_url: str

    @field_validator("github_url")
    @classmethod
    def validate_github_url(cls, v: str) -> str:
        url = v.strip().rstrip("/")
        # Strip .git suffix
        if url.endswith(".git"):
            url = url[:-4]
        # Strip query params and fragment
        url = url.split("?")[0].split("#")[0]
        if not _GITHUB_URL_RE.match(url):
            raise ValueError(
                "Invalid GitHub URL. Expected: https://github.com/owner/repo"
            )
        return url


class SummarizeResponse(BaseModel):
    summary: str
    technologies: list[str]
    structure: str


class ErrorResponse(BaseModel):
    status: str = "error"
    message: str
