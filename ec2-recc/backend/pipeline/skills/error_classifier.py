"""
pipeline/skills/error_classifier.py
──────────────────────────────────────
Skill 2 — Error Classifier

Categorises the failure into one of the predefined types
(OOM, CPU, DISK, NETWORK, APPLICATION, KERNEL, AUTH, CONFIG, UNKNOWN)
and reports severity + confidence.
"""

import json
import logging
from typing import Any, Dict

from langchain_core.output_parsers import StrOutputParser

from pipeline.prompts import ERROR_CLASSIFIER_PROMPT
from pipeline.skills._helpers import get_llm, parse_json, truncate_events, skill_error

logger = logging.getLogger(__name__)

SKILL_NAME = "error_classifier"


def run_error_classifier(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Invoke the Error Classifier skill.

    Input state keys used:
        - instance_id  (str)
        - region       (str)
        - model_id     (str | None)
        - raw_logs     (dict)
        - ec2_data     (dict)  — output of EC2StatusCollector.collect()
        - metrics      (dict)  — output of CloudWatchMetricsCollector.collect_all_metrics()

    Returns a dict with keys:
        issue, severity, failure_category, probable_cause,
        supporting_evidence, suggested_fix, confidence, skill
    """
    logger.info("[%s] Starting …", SKILL_NAME)
    try:
        llm   = get_llm(state["region"], state.get("model_id"))
        chain = ERROR_CLASSIFIER_PROMPT | llm | StrOutputParser()

        raw_logs = state.get("raw_logs", {})
        ec2_data = state.get("ec2_data", {})

        resp = chain.invoke(
            {
                "instance_id":    state["instance_id"],
                "instance_state": ec2_data.get("info", {}).get("state", "unknown"),
                "status_checks":  json.dumps(ec2_data.get("status", {}), indent=2)[:1_500],
                "logs":           truncate_events(raw_logs.get("events", []))
                                  or "No log events available.",
                "metrics_summary": json.dumps(
                    state.get("metrics", {}).get("summary", {}), indent=2
                ),
            }
        )

        result = parse_json(resp)
        result["skill"] = SKILL_NAME
        logger.info(
            "[%s] Done — category=%s confidence=%s",
            SKILL_NAME,
            result.get("failure_category"),
            result.get("confidence"),
        )
        return result

    except Exception as exc:
        logger.error("[%s] Failed: %s", SKILL_NAME, exc, exc_info=True)
        return skill_error(SKILL_NAME, exc)
