"""
pipeline/skills/log_summarizer.py
───────────────────────────────────
Skill 1 — Log Summarizer

Condenses raw CloudWatch log events into a structured summary,
highlighting the primary issue, probable cause, and key evidence.
"""

import logging
from typing import Any, Dict

from langchain_core.output_parsers import StrOutputParser

from pipeline.prompts import LOG_SUMMARIZER_PROMPT
from pipeline.skills._helpers import get_llm, parse_json, truncate_events, skill_error

logger = logging.getLogger(__name__)

SKILL_NAME = "log_summarizer"


def run_log_summarizer(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Invoke the Log Summarizer skill against the state's raw CloudWatch log events.

    Input state keys used:
        - instance_id  (str)
        - region       (str)
        - model_id     (str | None)
        - raw_logs     (dict)  — output of CloudWatchLogsCollector.collect_all_logs()

    Returns a dict with keys:
        issue, severity, probable_cause, supporting_evidence,
        suggested_fix, summary, skill
    """
    logger.info("[%s] Starting …", SKILL_NAME)
    try:
        llm   = get_llm(state["region"], state.get("model_id"))
        chain = LOG_SUMMARIZER_PROMPT | llm | StrOutputParser()

        raw_logs = state.get("raw_logs", {})
        log_text = truncate_events(raw_logs.get("events", []))

        resp = chain.invoke(
            {
                "instance_id": state["instance_id"],
                "time_range":  str(raw_logs.get("time_range", {})),
                "log_groups":  str(raw_logs.get("log_groups", [])),
                "logs":        log_text or "No log events found in the analyzed time window.",
            }
        )

        result = parse_json(resp)
        result["skill"] = SKILL_NAME
        logger.info("[%s] Done — severity=%s", SKILL_NAME, result.get("severity"))
        return result

    except Exception as exc:
        logger.error("[%s] Failed: %s", SKILL_NAME, exc, exc_info=True)
        return skill_error(SKILL_NAME, exc)
