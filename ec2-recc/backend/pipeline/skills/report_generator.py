"""
pipeline/skills/report_generator.py
──────────────────────────────────────
Final synthesis — Report Generator

Not counted as one of the five analysis skills; it runs last in the
graph and produces the structured incident report that is returned
to the caller.
"""

import json
import logging
from datetime import datetime
from typing import Any, Dict

from langchain_core.output_parsers import StrOutputParser

from pipeline.prompts import REPORT_GENERATOR_PROMPT
from pipeline.skills._helpers import get_llm, parse_json

logger = logging.getLogger(__name__)

SKILL_NAME = "report_generator"


def run_report_generator(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Invoke the Report Generator (final LLM synthesis step).

    Input state keys used:
        - instance_id   (str)
        - region        (str)
        - model_id      (str | None)
        - ec2_data      (dict)
        - skill_outputs (dict)
        - timeline      (list)

    Returns a dict with keys:
        executive_summary, technical_summary, overall_severity,
        root_cause, contributing_factors, recommended_actions,
        prevention_plan, estimated_impact
    """
    logger.info("[%s] Starting …", SKILL_NAME)
    try:
        llm   = get_llm(state["region"], state.get("model_id"))
        chain = REPORT_GENERATOR_PROMPT | llm | StrOutputParser()

        ec2_data = state.get("ec2_data", {})

        resp = chain.invoke(
            {
                "instance_id":      state["instance_id"],
                "region":           state["region"],
                "instance_type":    ec2_data.get("info", {}).get("instance_type", "unknown"),
                "analysis_time":    datetime.utcnow().isoformat(),
                "all_skill_outputs": json.dumps(
                    state.get("skill_outputs", {}), indent=2
                )[:6_000],
                "timeline": json.dumps(
                    state.get("timeline", [])[:30], indent=2
                )[:2_000],
            }
        )

        result = parse_json(resp)
        logger.info("[%s] Done", SKILL_NAME)
        return result

    except Exception as exc:
        logger.error("[%s] Failed: %s", SKILL_NAME, exc, exc_info=True)
        return {
            "executive_summary":    f"Report generation failed: {exc}",
            "technical_summary":    "",
            "overall_severity":     "UNKNOWN",
            "root_cause":           str(exc),
            "contributing_factors": [],
            "recommended_actions":  [],
            "prevention_plan":      "",
            "estimated_impact":     "Unknown",
        }
