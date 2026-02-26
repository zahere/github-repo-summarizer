from app.config import settings


def estimate_tokens(text: str) -> int:
    """Estimate token count using the ~4 chars per token heuristic."""
    return len(text) // 4


def build_context(directory_tree: str, file_contents: dict[str, str]) -> str:
    """Assemble the context string within the token budget.

    Includes the directory tree first, then file contents in the order
    provided (which should already be priority-sorted).
    """
    budget = settings.MAX_CONTEXT_TOKENS
    parts: list[str] = []

    # Always include directory structure
    tree_section = f"=== DIRECTORY STRUCTURE ===\n{directory_tree}\n"
    tree_tokens = estimate_tokens(tree_section)
    if tree_tokens > budget // 4:
        # Truncate tree if it's eating too much budget
        max_chars = (budget // 4) * 4
        tree_section = tree_section[:max_chars] + "\n... (truncated)\n"
        tree_tokens = estimate_tokens(tree_section)

    parts.append(tree_section)
    remaining = budget - tree_tokens

    # Add file contents in priority order
    for path, content in file_contents.items():
        file_section = f"=== FILE: {path} ===\n{content}\n"
        file_tokens = estimate_tokens(file_section)

        if file_tokens <= remaining:
            parts.append(file_section)
            remaining -= file_tokens
        elif remaining > 200:
            # Truncate last file to fit remaining budget
            max_chars = remaining * 4
            truncated = file_section[:max_chars]
            parts.append(truncated + "\n... (file truncated)\n")
            remaining = 0
            break
        else:
            break

    return "\n".join(parts)
