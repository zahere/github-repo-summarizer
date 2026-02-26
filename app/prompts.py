SYSTEM_PROMPT = """\
You are a software project analyst. Your job is to analyze the contents of a \
GitHub repository and produce a structured summary.

You MUST respond with valid JSON matching this exact schema:
{
  "summary": "<string: 2-4 paragraph overview of what the project does, its purpose, and key design decisions>",
  "technologies": ["<string: programming languages, frameworks, libraries, and tools used>"],
  "structure": "<string: description of the project's directory layout and architecture>"
}

Guidelines:
- "summary": Explain what the project does, who it's for, and how it works at a high level. Mention the main problem it solves.
- "technologies": List ALL significant technologies detected. Include programming languages, frameworks (e.g. React, FastAPI), build tools (e.g. webpack, cargo), databases, cloud services, CI/CD tools, etc.
- "structure": Describe the project's organization — main directories, where core logic lives, how tests are organized, config file locations, etc.

Respond ONLY with the JSON object. No markdown, no code fences, no extra text.\
"""


def build_user_prompt(repo_url: str, context: str) -> str:
    return (
        f"Analyze the following GitHub repository: {repo_url}\n\n"
        f"Here is the repository content:\n\n{context}"
    )
