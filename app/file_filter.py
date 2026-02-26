import os

from app.github_client import TreeEntry
from app.config import settings

# Directories to always skip
SKIP_DIRS: set[str] = {
    "node_modules", ".git", "vendor", "dist", "build", "__pycache__",
    ".venv", "venv", "env", "target", ".idea", ".vscode", ".settings",
    ".gradle", ".mvn", "bower_components", ".tox", ".mypy_cache",
    ".pytest_cache", ".ruff_cache", "coverage", ".nyc_output",
    ".next", ".nuxt", ".cache", "eggs", ".eggs", "site-packages",
}

# Extensions to always skip (binary, generated, media, data files)
SKIP_EXTENSIONS: set[str] = {
    ".pyc", ".pyo", ".class", ".o", ".so", ".dylib", ".dll", ".exe",
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".bmp", ".webp",
    ".mp4", ".mp3", ".wav", ".avi", ".mov", ".flv",
    ".zip", ".tar", ".gz", ".bz2", ".rar", ".7z", ".jar", ".war",
    ".lock", ".min.js", ".min.css", ".map",
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".woff", ".woff2", ".ttf", ".eot", ".otf",
    ".db", ".sqlite", ".sqlite3",
    ".bin", ".dat", ".npy", ".npz",
    ".pb", ".onnx", ".h5", ".hdf5", ".pt", ".pth",
}

# Exact filenames to always skip
SKIP_FILES: set[str] = {
    "package-lock.json", "yarn.lock", "poetry.lock", "pnpm-lock.yaml",
    "Pipfile.lock", "composer.lock", "Gemfile.lock", "Cargo.lock",
    ".DS_Store", "Thumbs.db", ".gitattributes",
}

# README patterns (tier 1)
README_PATTERNS: set[str] = {
    "readme.md", "readme.rst", "readme.txt", "readme",
}

# Config files (tier 2)
CONFIG_FILES: set[str] = {
    "package.json", "pyproject.toml", "setup.py", "setup.cfg",
    "cargo.toml", "go.mod", "go.sum", "pom.xml", "build.gradle",
    "build.gradle.kts", "gemfile", "composer.json",
    "dockerfile", "docker-compose.yml", "docker-compose.yaml",
    "makefile", "cmakelists.txt",
    ".github/workflows", "jenkinsfile", ".gitlab-ci.yml",
    ".travis.yml", "tox.ini", "tsconfig.json", "webpack.config.js",
    "vite.config.ts", "vite.config.js", "rollup.config.js",
    ".eslintrc.json", ".eslintrc.js", ".prettierrc",
    "requirements.txt", "environment.yml",
}

# Entry point base names (tier 3)
ENTRY_POINT_BASES: set[str] = {
    "main", "app", "index", "server", "cli", "run", "manage",
    "__main__", "wsgi", "asgi",
}


def _should_skip_path(path: str) -> bool:
    """Check if a path should be skipped based on directory or file rules."""
    parts = path.split("/")

    # Check directory components
    for part in parts[:-1]:
        if part.lower() in SKIP_DIRS:
            return True

    filename = parts[-1]

    # Check exact filename matches
    if filename in SKIP_FILES:
        return True

    # Check extension
    _, ext = os.path.splitext(filename)
    if ext.lower() in SKIP_EXTENSIONS:
        return True

    return False


def _get_priority(path: str) -> int:
    """Assign a priority tier to a file path (lower = higher priority)."""
    filename = os.path.basename(path).lower()
    name_without_ext = os.path.splitext(filename)[0]

    # Tier 1: README files
    if filename in README_PATTERNS or name_without_ext == "readme":
        return 1

    # Tier 2: Config files
    path_lower = path.lower()
    for config in CONFIG_FILES:
        if path_lower == config or path_lower.endswith("/" + config):
            return 2
        if config in path_lower and "/" not in config:
            return 2
    # CI config directories
    if ".github/workflows" in path_lower:
        return 2

    # Tier 3: Entry points
    if name_without_ext in ENTRY_POINT_BASES:
        return 3

    # Tier 5: Test files (lowest priority)
    if "test" in path_lower or "spec" in path_lower or "__tests__" in path_lower:
        return 5

    # Tier 4: Other source files
    return 4


def filter_and_prioritize(entries: list[TreeEntry]) -> list[str]:
    """Filter tree entries and return file paths sorted by priority."""
    blob_entries = [e for e in entries if e.type == "blob"]

    # Apply skip rules and size limit
    candidates: list[TreeEntry] = []
    for entry in blob_entries:
        if _should_skip_path(entry.path):
            continue
        if entry.size is not None and entry.size > settings.MAX_FILE_SIZE_BYTES:
            continue
        candidates.append(entry)

    # Sort by priority, then depth (shallow first), then alphabetically
    def sort_key(entry: TreeEntry) -> tuple[int, int, str]:
        priority = _get_priority(entry.path)
        depth = entry.path.count("/")
        return priority, depth, entry.path

    candidates.sort(key=sort_key)

    # Cap at MAX_FILES_TO_FETCH
    paths = [e.path for e in candidates[: settings.MAX_FILES_TO_FETCH]]
    return paths


def build_directory_tree(entries: list[TreeEntry]) -> str:
    """Build a visual directory tree string from tree entries."""
    lines: list[str] = []
    for entry in entries:
        if _should_skip_path(entry.path) and entry.type == "blob":
            continue
        # Skip entire directories that are in skip list
        parts = entry.path.split("/")
        skip = False
        for part in parts:
            if part.lower() in SKIP_DIRS:
                skip = True
                break
        if skip:
            continue

        indent = "  " * entry.path.count("/")
        name = os.path.basename(entry.path)
        if entry.type == "tree":
            lines.append(f"{indent}{name}/")
        else:
            lines.append(f"{indent}{name}")

    # Truncate if too long
    if len(lines) > 500:
        omitted = len(lines) - 500
        lines = lines[:500]
        lines.append(f"  ... ({omitted} more entries)")

    return "\n".join(lines)
