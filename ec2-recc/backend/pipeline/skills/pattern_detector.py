"""
pipeline/skills/pattern_detector.py
──────────────────────────────────────
Skill 4 — Pattern Detector

Scans the chronological log stream for repeated errors, temporal
bursts, error cascades, and other anomalous patterns that might
indicate the true root cause.
"""

import logging
from typing import Any, Dict

from langchain_core.output_parsers import StrOutputParser

from pipeline.prompts import PATTERN_DETECTOR_PROMPT
from pipeline.skills._helpers import get_llm, parse_json, truncate_events, skill_error

logger = logging.getLogger(__name__)

SKILL_NAME = "pattern_detector"


def run_pattern_detector(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Invoke the Pattern Detector skill.

    Input state keys used:
        - instance_id  (str)
        - region       (str)
        - model_id     (str | None)
        - raw_logs     (dict)

    Returns a dict with keys:
        issue, severity, probable_cause, supporting_evidence,
        suggested_fix, patterns_found, skill
    """
    logger.info("[%s] Starting …", SKILL_NAME)
    try:
        llm   = get_llm(state["region"], state.get("model_id"))
        chain = PATTERN_DETECTOR_PROMPT | llm | StrOutputParser()

        raw_logs = state.get("raw_logs", {})

        resp = chain.invoke(
            {
                "instance_id": state["instance_id"],
                "time_range":  str(raw_logs.get("time_range", {})),
                "logs":        truncate_events(raw_logs.get("events", []))
                               or "No log events available.",
            }
        )

        result = parse_json(resp)
        result["skill"] = SKILL_NAME
        n = len(result.get("patterns_found", []))
        logger.info("[%s] Done — %d patterns found", SKILL_NAME, n)
        return result

    except Exception as exc:
        logger.error("[%s] Failed: %s", SKILL_NAME, exc, exc_info=True)
        return skill_error(SKILL_NAME, exc)
