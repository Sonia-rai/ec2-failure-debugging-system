"""
pipeline/skills/fix_suggester.py
───────────────────────────────────
Skill 5 — Fix Suggester

Synthesises the outputs of the first four skills and produces
prioritised, command-level remediation steps plus long-term
architectural recommendations.

NOTE: This skill must run *after* the other four because it
      reads from state["skill_outputs"].
"""

import json
import logging
from typing import Any, Dict

from langchain_core.output_parsers import StrOutputParser

from pipeline.prompts import FIX_SUGGESTER_PROMPT
from pipeline.skills._helpers import get_llm, parse_json, skill_error

logger = logging.getLogger(__name__)

SKILL_NAME = "fix_suggester"


def run_fix_suggester(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Invoke the Fix Suggester skill.

    Input state keys used:
        - instance_id   (str)
        - region        (str)
        - model_id      (str | None)
        - ec2_data      (dict)
        - skill_outputs (dict)  — must contain outputs from the first 4 skills

    Returns a dict with keys:
        issue, severity, probable_cause, supporting_evidence,
        suggested_fix, immediate_actions, long_term_recommendations,
        prevention, skill
    """
    logger.info("[%s] Starting …", SKILL_NAME)
    try:
        llm   = get_llm(state["region"], state.get("model_id"))
        chain = FIX_SUGGESTER_PROMPT | llm | StrOutputParser()

        ec2_data = state.get("ec2_data", {})
        skills   = state.get("skill_outputs", {})

        resp = chain.invoke(
            {
                "instance_id":         state["instance_id"],
                "instance_type":       ec2_data.get("info", {}).get("instance_type", "unknown"),
                "region":              state["region"],
                "log_summary":         json.dumps(skills.get("log_summarizer", {}),   indent=2)[:1_500],
                "error_classification": json.dumps(skills.get("error_classifier", {}), indent=2)[:1_500],
                "resource_analysis":   json.dumps(skills.get("resource_analyzer", {}), indent=2)[:1_500],
                "patterns":            json.dumps(skills.get("pattern_detector", {}),  indent=2)[:1_500],
                "instance_status":     json.dumps(ec2_data.get("status", {}),          indent=2)[:1_000],
            }
        )

        result = parse_json(resp)
        result["skill"] = SKILL_NAME
        logger.info("[%s] Done — severity=%s", SKILL_NAME, result.get("severity"))
        return result

    except Exception as exc:
        logger.error("[%s] Failed: %s", SKILL_NAME, exc, exc_info=True)
        return skill_error(SKILL_NAME, exc)
