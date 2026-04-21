"""
pipeline/skills/_helpers.py
────────────────────────────
Shared utilities imported by every individual skill module.
Keep this file small and side-effect-free.
"""

import json
import logging
import re
from typing import Any, Dict, List

from langchain_aws import ChatBedrockConverse
from langchain_core.output_parsers import StrOutputParser  # noqa: F401 – re-exported for skills

logger = logging.getLogger(__name__)

DEFAULT_MODEL_ID = "anthropic.claude-3-5-sonnet-20241022-v2:0"


# ── LLM factory ──────────────────────────────────────────────────────────────

def get_llm(region: str, model_id: str | None = None) -> ChatBedrockConverse:
    """
    Return a ChatBedrockConverse instance.
    Uses the Converse API — required for cross-region inference profiles
    (ap.anthropic.*, us.anthropic.*, eu.anthropic.*).
    """
    return ChatBedrockConverse(
        model=model_id or DEFAULT_MODEL_ID,
        region_name=region,
        max_tokens=4096,
        temperature=0,
    )


# ── JSON extraction ───────────────────────────────────────────────────────────

def parse_json(text: str) -> Dict[str, Any]:
    """
    Robustly extract a JSON object from an LLM response.
    Tries three strategies in order:
      1. Direct json.loads
      2. Strip markdown code-fence  (```json ... ```)
      3. Grab the first { … } block
    Falls back to a safe error dict if all three fail.
    """
    text = text.strip()

    # 1 — direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 2 — strip markdown fence
    m = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass

    # 3 — grab first {...} block
    m = re.search(r"\{[\s\S]*\}", text)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            pass

    logger.warning("[_helpers] Could not parse JSON from LLM response")
    return {
        "issue": "JSON parse error",
        "severity": "MEDIUM",
        "probable_cause": "LLM returned non-JSON output",
        "supporting_evidence": [text[:500]],
        "suggested_fix": "Review LLM prompt / response",
    }


# ── Log serialiser ────────────────────────────────────────────────────────────

def truncate_events(events: List[Dict], max_chars: int = 6_000) -> str:
    """
    Serialise a list of log-event dicts into a single string,
    capped at *max_chars* to stay within LLM context limits.
    """
    lines: List[str] = []
    total = 0
    for ev in events:
        line = (
            f"[{ev.get('timestamp_str', '')}]"
            f"[{ev.get('log_group', '')}] "
            f"{ev.get('message', '')}"
        )
        total += len(line) + 1
        if total > max_chars:
            lines.append(f"... [{len(events) - len(lines)} more events truncated]")
            break
        lines.append(line)
    return "\n".join(lines)


# ── Skill error fallback ──────────────────────────────────────────────────────

def skill_error(name: str, exc: Exception) -> Dict[str, Any]:
    """Standard error response emitted by a skill when it raises an exception."""
    return {
        "skill": name,
        "issue": "Skill execution error",
        "severity": "LOW",
        "probable_cause": str(exc),
        "supporting_evidence": [],
        "suggested_fix": "Check backend logs for the full traceback",
    }
