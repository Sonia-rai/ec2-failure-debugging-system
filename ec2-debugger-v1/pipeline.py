"""
pipeline.py
-----------
LangGraph pipeline that orchestrates all 5 skills sequentially.

Graph flow:
  START
    → preprocess        (clean and prepare input data)
    → log_summarize     (Skill 1)
    → error_classify    (Skill 2)
    → resource_analyze  (Skill 3)
    → pattern_detect    (Skill 4)
    → fix_suggest       (Skill 5 — takes all previous outputs)
    → aggregate         (combine into final report)
  END
"""

import os
from typing import TypedDict
from dotenv import load_dotenv

from langchain_aws import ChatBedrock
from langgraph.graph import StateGraph, START, END

from skills import log_summarizer, error_classifier, resource_analyzer, pattern_detector, fix_suggester

load_dotenv()


# ─────────────────────────────────────────────
# 1. Define the shared state
#    Every node reads from and writes to this.
# ─────────────────────────────────────────────

class DebugState(TypedDict):
    # Raw inputs
    instance_id: str
    instance_status: str
    raw_logs: list[str]
    metrics: dict

    # Skill outputs (filled in as pipeline runs)
    log_summary: dict
    error_classification: dict
    resource_analysis: dict
    pattern_detection: dict
    fix_suggestions: dict

    # Final aggregated report
    report: dict


# ─────────────────────────────────────────────
# 2. Initialize the LLM (Bedrock)
# ─────────────────────────────────────────────

def get_llm() -> ChatBedrock:
    return ChatBedrock(
        model_id=os.getenv("BEDROCK_MODEL_ID"),
        region_name=os.getenv("AWS_REGION"),
        credentials_profile_name=None,  # add this line
        model_kwargs={"max_tokens": 1024}
    )


# ─────────────────────────────────────────────
# 3. Define each node (one function per step)
# ─────────────────────────────────────────────

def preprocess_node(state: DebugState) -> DebugState:
    """
    Clean the raw logs:
    - Strip empty lines
    - Keep only WARNING and ERROR lines for analysis
      (INFO lines add noise; they're still in raw_logs for timeline use later)
    """
    print("  [1/6] Preprocessing logs...")

    filtered = [
        line for line in state["raw_logs"]
        if any(level in line for level in ["ERROR", "WARNING", "CRITICAL", "FATAL"])
    ]

    # If filtering leaves too few lines, use all logs
    if len(filtered) < 5:
        filtered = state["raw_logs"]

    # Write filtered logs back — we use them in all skill nodes
    state["raw_logs"] = filtered
    return state


def log_summarize_node(state: DebugState) -> DebugState:
    print("  [2/6] Running Log Summarizer...")
    llm = get_llm()
    result = log_summarizer.run(llm, state["raw_logs"])
    state["log_summary"] = result
    return state


def error_classify_node(state: DebugState) -> DebugState:
    print("  [3/6] Running Error Classifier...")
    llm = get_llm()
    result = error_classifier.run(llm, state["raw_logs"])
    state["error_classification"] = result
    return state


def resource_analyze_node(state: DebugState) -> DebugState:
    print("  [4/6] Running Resource Analyzer...")
    llm = get_llm()
    result = resource_analyzer.run(llm, state["metrics"])
    state["resource_analysis"] = result
    return state


def pattern_detect_node(state: DebugState) -> DebugState:
    print("  [5/6] Running Pattern Detector...")
    llm = get_llm()
    result = pattern_detector.run(llm, state["raw_logs"])
    state["pattern_detection"] = result
    return state


def fix_suggest_node(state: DebugState) -> DebugState:
    print("  [6/6] Running Fix Suggester...")
    llm = get_llm()

    # Pass all previous skill outputs together
    all_findings = [
        state["log_summary"],
        state["error_classification"],
        state["resource_analysis"],
        state["pattern_detection"],
    ]

    result = fix_suggester.run(llm, all_findings)
    state["fix_suggestions"] = result
    return state


def aggregate_node(state: DebugState) -> DebugState:
    """
    Combine all skill outputs into one clean final report.
    No LLM call needed here — just structure the data.
    """
    print("  [+] Aggregating results into final report...")

    # Pick the highest severity across all skills
    severity_rank = {"low": 1, "medium": 2, "high": 3, "critical": 4}
    all_severities = [
        state.get("log_summary", {}).get("severity", "low"),
        state.get("error_classification", {}).get("severity", "low"),
        state.get("resource_analysis", {}).get("severity", "low"),
        state.get("pattern_detection", {}).get("severity", "low"),
        state.get("fix_suggestions", {}).get("severity", "low"),
    ]
    highest_severity = max(all_severities, key=lambda s: severity_rank.get(s, 0))

    state["report"] = {
        "instance_id": state["instance_id"],
        "instance_status": state["instance_status"],
        "overall_severity": highest_severity,

        "summary": state.get("log_summary", {}).get("issue", "N/A"),
        "root_cause": state.get("fix_suggestions", {}).get("probable_cause", "N/A"),

        "findings": {
            "log_summary":          state.get("log_summary", {}),
            "error_classification": state.get("error_classification", {}),
            "resource_analysis":    state.get("resource_analysis", {}),
            "pattern_detection":    state.get("pattern_detection", {}),
        },

        "recommended_actions": state.get("fix_suggestions", {}).get("suggested_fix", []),
        "supporting_evidence":  state.get("fix_suggestions", {}).get("supporting_evidence", []),
    }

    return state


# ─────────────────────────────────────────────
# 4. Build the graph
# ─────────────────────────────────────────────

def build_pipeline() -> StateGraph:
    graph = StateGraph(DebugState)

    # Add all nodes
    graph.add_node("preprocess",       preprocess_node)
    graph.add_node("log_summarize",    log_summarize_node)
    graph.add_node("error_classify",   error_classify_node)
    graph.add_node("resource_analyze", resource_analyze_node)
    graph.add_node("pattern_detect",   pattern_detect_node)
    graph.add_node("fix_suggest",      fix_suggest_node)
    graph.add_node("aggregate",        aggregate_node)

    # Connect edges (sequential flow for MVP)
    graph.add_edge(START,              "preprocess")
    graph.add_edge("preprocess",       "log_summarize")
    graph.add_edge("log_summarize",    "error_classify")
    graph.add_edge("error_classify",   "resource_analyze")
    graph.add_edge("resource_analyze", "pattern_detect")
    graph.add_edge("pattern_detect",   "fix_suggest")
    graph.add_edge("fix_suggest",      "aggregate")
    graph.add_edge("aggregate",        END)

    return graph.compile()


# ─────────────────────────────────────────────
# 5. Public function — run the full pipeline
# ─────────────────────────────────────────────

def run_pipeline(data: dict) -> dict:
    """
    data: the parsed JSON from your input file (mock or real).
    Returns the final report dict.
    """
    pipeline = build_pipeline()

    initial_state = DebugState(
        instance_id=data.get("instance_id", "unknown"),
        instance_status=data.get("instance_status", "unknown"),
        raw_logs=data.get("logs", []),
        metrics=data.get("metrics", {}),
        log_summary={},
        error_classification={},
        resource_analysis={},
        pattern_detection={},
        fix_suggestions={},
        report={},
    )

    final_state = pipeline.invoke(initial_state)
    return final_state["report"]
