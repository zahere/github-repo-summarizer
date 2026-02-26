import json
import logging
import re

from openai import AsyncOpenAI

from app.config import settings
from app.exceptions import LLMError
from app.models import SummarizeResponse
from app.prompts import SYSTEM_PROMPT, build_user_prompt

logger = logging.getLogger(__name__)

LLM_TIMEOUT = 60.0


_llm_client: AsyncOpenAI | None = None


def _get_client() -> AsyncOpenAI:
    global _llm_client
    if _llm_client is None:
        _llm_client = AsyncOpenAI(
            base_url=settings.NEBIUS_BASE_URL,
            api_key=settings.NEBIUS_API_KEY,
        )
    return _llm_client


def _extract_json(text: str) -> dict:
    """Attempt to extract a JSON object from potentially malformed LLM output."""
    # First, try direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try to find JSON within markdown code fences
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence_match:
        try:
            return json.loads(fence_match.group(1))
        except json.JSONDecodeError:
            pass

    # Try to find any JSON object in the text
    brace_match = re.search(r"\{.*\}", text, re.DOTALL)
    if brace_match:
        try:
            return json.loads(brace_match.group(0))
        except json.JSONDecodeError:
            pass

    raise LLMError("Failed to parse LLM response")


async def generate_summary(repo_url: str, context: str) -> SummarizeResponse:
    """Call the LLM to generate a repository summary."""
    client = _get_client()
    user_prompt = build_user_prompt(repo_url, context)

    logger.info("Calling LLM for repo: %s (context ~%d tokens)", repo_url, len(context) // 4)

    try:
        response = await client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.1,
            max_tokens=2000,
            timeout=LLM_TIMEOUT,
        )
    except Exception as exc:
        logger.error("LLM API call failed: %s", exc)
        raise LLMError("LLM service unavailable") from exc

    raw_content = response.choices[0].message.content
    if not raw_content:
        raise LLMError("LLM returned empty response")

    logger.debug("LLM raw response: %s", raw_content[:500])

    data = _extract_json(raw_content)

    try:
        return SummarizeResponse(**data)
    except Exception as exc:
        logger.error("Failed to validate LLM response against schema: %s", exc)
        raise LLMError("Failed to parse LLM response") from exc
