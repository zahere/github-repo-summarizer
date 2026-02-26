# GitHub Repository Summarizer API

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic v2](https://img.shields.io/badge/Pydantic-v2-e92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow)](LICENSE)

[![GitHub](https://img.shields.io/badge/github-%23121011.svg?style=for-the-badge&logo=github&logoColor=white)](https://github.com/zahere)
[![LinkedIn](https://img.shields.io/badge/linkedin-%230077B5.svg?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/zahere)

A FastAPI service that takes a GitHub repository URL, fetches its contents via the GitHub API, and returns an LLM-generated summary including technologies used, project structure, and interesting facts.

## Quick Start

### 1. Set up environment

**Using [uv](https://docs.astral.sh/uv/) (recommended):**

```bash
uv venv .venv
source .venv/bin/activate
uv pip install -e .
```

**Using pip:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e .
```

### 2. Configure environment variables

```bash
cp .env.example .env
# Edit .env and set your NEBIUS_API_KEY
```

**Required:**

- `NEBIUS_API_KEY` — Your Nebius AI Studio API key

**Optional:**

- `GITHUB_TOKEN` — GitHub personal access token (increases rate limit from 60 to 5,000 requests/hour)
- `LLM_MODEL` — Model to use (default: `Qwen/Qwen3-235B-A22B-Instruct-2507`)
- `MAX_CONTEXT_TOKENS` — Token budget for LLM context (default: `100000`)
- `MAX_FILE_SIZE_BYTES` — Max individual file size to fetch (default: `100000`)
- `MAX_FILES_TO_FETCH` — Max number of files to include (default: `40`)

### 3. Run the server

```bash
uvicorn app.main:app --port 8000
```

### 4. Test it

```bash
# Health check
curl http://localhost:8000/health

# Summarize a repository
curl -X POST http://localhost:8000/summarize \
  -H "Content-Type: application/json" \
  -d '{"github_url": "https://github.com/psf/requests"}'
```

## API Endpoints

### `GET /health`

Returns service health status.

**Response:** `{"status": "ok"}`

### `POST /summarize`

Analyzes a GitHub repository and returns a structured summary.

**Request body:**

```json
{
  "github_url": "https://github.com/owner/repo"
}
```

**Response:**

```json
{
  "summary": "Multi-paragraph description of the project...",
  "technologies": ["Python", "FastAPI", "Docker"],
  "structure": "Description of the project's directory layout..."
}
```

**Error responses:**

```json
{
  "status": "error",
  "message": "Description of what went wrong"
}
```

| Status | Scenario                                       |
| ------ | ---------------------------------------------- |
| 422    | Invalid GitHub URL or empty repository         |
| 404    | Repository not found or private                |
| 429    | GitHub API rate limit exceeded                 |
| 502    | GitHub connection failure or LLM service error |

## Design Decisions

### Model Choice

**Qwen/Qwen3-235B-A22B-Instruct-2507** — selected for its 128K context window (fits large codebases), reliable JSON output with `response_format`, and cost-effectiveness as a MoE model (22B active params) within the $1 Nebius credit budget.

### Repository Content Handling

**What gets skipped (and why):**

- **Vendor/generated directories** (`node_modules/`, `dist/`, `build/`, `__pycache__/`, `.venv/`) — these are derived artifacts that tell nothing about the project's design
- **Binary and media files** (`.png`, `.jpg`, `.zip`, `.pdf`, `.woff`) — not readable as text, waste context budget
- **Lock files** (`package-lock.json`, `yarn.lock`, `poetry.lock`) — extremely large, auto-generated, add no architectural insight
- **Minified files** (`.min.js`, `.min.css`, `.map`) — unreadable, generated from source
- **Files over 100KB** — likely auto-generated or data files

**What gets included (prioritized by informativeness):**

1. **README files** (always first) — the single best source for understanding what a project does
2. **Config files** (`package.json`, `pyproject.toml`, `Dockerfile`, CI configs) — reveal the tech stack, dependencies, and build process
3. **Entry points** (`main.*`, `app.*`, `index.*`, `server.*`) — show the application's core logic and structure
4. **Other source files** (shallower directories first) — top-level files tend to be more architecturally significant than deeply nested ones
5. **Test files** (lowest priority) — included if token budget remains, useful but less critical than source code

### Context Management Strategy

The context window budget is set to ~100K tokens (out of 128K), reserving ~28K for the system prompt, user prompt framing, and model output. Token estimation uses a simple `len(text) / 4` heuristic — conservative enough that the budget absorbs estimation error without needing a tokenizer dependency.

The full directory tree is always included first (gives the LLM a bird's-eye view), then files are added in priority order until the budget is exhausted. If a file doesn't fully fit, it's truncated rather than skipped entirely. File content is fetched concurrently (10 parallel requests) to keep response times reasonable. This ensures the most informative files are always included while gracefully handling repositories of any size.

## Project Structure

```text
github-repo-summarizer/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI app, endpoints, lifespan
│   ├── config.py            # Settings via pydantic-settings
│   ├── models.py            # Request/response Pydantic schemas
│   ├── github_client.py     # GitHub API integration
│   ├── file_filter.py       # File filtering & prioritization
│   ├── context_builder.py   # Token budget & context assembly
│   ├── llm_client.py        # Nebius AI Studio LLM client
│   ├── prompts.py           # System & user prompt templates
│   └── exceptions.py        # Custom exceptions & error handlers
├── outputs/                 # Saved session results (git-ignored)
├── .env.example
├── .gitignore
├── pyproject.toml
└── README.md
```
