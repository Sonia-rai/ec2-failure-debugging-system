"""
pipeline/skills/resource_analyzer.py
───────────────────────────────────────
Skill 3 — Resource Analyzer

Analyses CloudWatch metric timeseries (CPU, memory, disk, network,
status checks) to identify resource bottlenecks and anomalies.
Only the last 10 datapoints per metric are forwarded to the LLM
to keep the prompt compact.
"""

import json
import logging
from typing import Any, Dict

from langchain_core.output_parsers import StrOutputParser

from pipeline.prompts import RESOURCE_ANALYZER_PROMPT
from pipeline.skills._helpers import get_llm, parse_json, skill_error

logger = logging.getLogger(__name__)

SKILL_NAME = "resource_analyzer"


def run_resource_analyzer(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Invoke the Resource Analyzer skill.

    Input state keys used:
        - instance_id  (str)
        - region       (str)
        - model_id     (str | None)
        - metrics      (dict)  — output of CloudWatchMetricsCollector.collect_all_metrics()
        - ec2_data     (dict)

    Returns a dict with keys:
        issue, severity, probable_cause, supporting_evidence,
        suggested_fix, resource_breakdown, skill
    """
    logger.info("[%s] Starting …", SKILL_NAME)
    try:
        llm   = get_llm(state["region"], state.get("model_id"))
        chain = RESOURCE_ANALYZER_PROMPT | llm | StrOutputParser()

        metrics  = state.get("metrics", {})
        ec2_data = state.get("ec2_data", {})

        # Send only stats + last 10 datapoints per metric to save tokens
        compact: Dict[str, Any] = {}
        for key, data in metrics.get("metrics", {}).items():
            if data:
                compact[key] = {
                    "stats":            data.get("stats", {}),
                    "recent_datapoints": data.get("datapoints", [])[-10:],
                }

        resp = chain.invoke(
            {
                "instance_id":   state["instance_id"],
                "instance_type": ec2_data.get("info", {}).get("instance_type", "unknown"),
                "metrics_data":  json.dumps(compact, indent=2)[:5_000],
                "status_checks": json.dumps(ec2_data.get("status", {}), indent=2)[:1_500],
            }
        )

        result = parse_json(resp)
        result["skill"] = SKILL_NAME
        logger.info("[%s] Done — severity=%s", SKILL_NAME, result.get("severity"))
        return result

    except Exception as exc:
        logger.error("[%s] Failed: %s", SKILL_NAME, exc, exc_info=True)
        return skill_error(SKILL_NAME, exc)
