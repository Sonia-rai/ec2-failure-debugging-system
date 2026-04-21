import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Any, Dict, List, Optional

from langgraph.graph import END, StateGraph
from typing_extensions import TypedDict

from data_collection.cloudwatch_logs import CloudWatchLogsCollector
from data_collection.cloudwatch_metrics import CloudWatchMetricsCollector
from data_collection.ec2_status import EC2StatusCollector
from pipeline.skills import (
    run_log_summarizer,
    run_error_classifier,
    run_resource_analyzer,
    run_pattern_detector,
    run_fix_suggester,
    run_report_generator,
)

logger = logging.getLogger(__name__)

# ── State Schema ─────────────────────────────────────────────────────────────

class AnalysisState(TypedDict):
    instance_id: str
    region: str
    lookback_hours: int
    model_id: Optional[str]
    raw_logs: Dict[str, Any]
    metrics: Dict[str, Any]
    ec2_data: Dict[str, Any]
    skill_outputs: Dict[str, Any]
    aggregated_results: Dict[str, Any]
    timeline: List[Dict[str, Any]]
    report: Dict[str, Any]
    error: Optional[str]
    progress: List[str]


# ── Node: Data Collection ─────────────────────────────────────────────────────

def collect_data_node(state: AnalysisState) -> Dict[str, Any]:
    """
    Collect real AWS data in parallel:
      • CloudWatch Logs    (auto-discover + fetch)
      • CloudWatch Metrics (all available metrics)
      • EC2 Instance Info + Status Checks
    """
    instance_id = state["instance_id"]
    region = state["region"]
    lookback_hours = state.get("lookback_hours", 24)
    progress = list(state.get("progress", []))
    progress.append("▶ Connecting to AWS and collecting real EC2 data …")
    logger.info(f"[collect_data] Starting for {instance_id} in {region}")

    try:
        with ThreadPoolExecutor(max_workers=3) as pool:
            logs_future = pool.submit(
                CloudWatchLogsCollector(region).collect_all_logs,
                instance_id, lookback_hours,
            )
            metrics_future = pool.submit(
                CloudWatchMetricsCollector(region).collect_all_metrics,
                instance_id, lookback_hours,
            )
            ec2_future = pool.submit(
                EC2StatusCollector(region).collect, instance_id
            )

            raw_logs = logs_future.result()
            metrics = metrics_future.result()
            ec2_data = ec2_future.result()

        progress.append(
            f"✓ Logs: {raw_logs['total_events']} events from "
            f"{len(raw_logs['log_groups'])} log groups"
        )
        progress.append(
            f"✓ Metrics: {len(metrics['available_metrics'])} streams | "
            f"Alerts: {len(metrics['summary'].get('alerts', []))}"
        )
        progress.append(
            f"✓ EC2 state: {ec2_data['info'].get('state', 'unknown')} | "
            f"Healthy: {ec2_data['status'].get('is_healthy', '?')}"
        )
        logger.info("[collect_data] Complete")
        return {"raw_logs": raw_logs, "metrics": metrics, "ec2_data": ec2_data, "progress": progress}

    except Exception as exc:
        logger.error(f"[collect_data] Failed: {exc}", exc_info=True)
        return {"error": str(exc), "progress": progress + [f"✗ Data collection error: {exc}"]}


# ── Node: Parallel Skills ─────────────────────────────────────────────────────

def parallel_skills_node(state: AnalysisState) -> Dict[str, Any]:
    """
    Run the first 4 analysis skills concurrently (ThreadPoolExecutor).
    Then run Fix Suggester serially so it can use the first 4 outputs.
    """
    progress = list(state.get("progress", []))
    progress.append("▶ Running 5 AI analysis skills via AWS Bedrock …")
    logger.info("[parallel_skills] Starting parallel skill execution")

    first_four = {
        "log_summarizer":   run_log_summarizer,
        "error_classifier": run_error_classifier,
        "resource_analyzer": run_resource_analyzer,
        "pattern_detector": run_pattern_detector,
    }

    skill_outputs: Dict[str, Any] = {}

    with ThreadPoolExecutor(max_workers=4) as pool:
        future_map = {
            pool.submit(fn, state): name
            for name, fn in first_four.items()
        }
        for fut in as_completed(future_map):
            name = future_map[fut]
            try:
                skill_outputs[name] = fut.result()
                progress.append(
                    f"✓ {name.replace('_', ' ').title()} — "
                    f"severity: {skill_outputs[name].get('severity', '?')}"
                )
            except Exception as exc:
                logger.error(f"[parallel_skills] {name} error: {exc}")
                skill_outputs[name] = {
                    "skill": name,
                    "issue": "Skill error",
                    "severity": "LOW",
                    "probable_cause": str(exc),
                    "supporting_evidence": [],
                    "suggested_fix": "Check backend logs",
                }

    # Fix Suggester needs the first four outputs
    state_with_skills = {**state, "skill_outputs": skill_outputs}
    try:
        skill_outputs["fix_suggester"] = run_fix_suggester(state_with_skills)
        progress.append(
            f"✓ Fix Suggester — severity: {skill_outputs['fix_suggester'].get('severity', '?')}"
        )
    except Exception as exc:
        logger.error(f"[parallel_skills] fix_suggester error: {exc}")
        skill_outputs["fix_suggester"] = {
            "skill": "fix_suggester",
            "issue": "Fix suggestion failed",
            "severity": "LOW",
            "probable_cause": str(exc),
            "supporting_evidence": [],
            "suggested_fix": "Manual investigation required",
        }

    logger.info("[parallel_skills] All skills complete")
    return {"skill_outputs": skill_outputs, "progress": progress}


# ── Node: Aggregation ─────────────────────────────────────────────────────────

def aggregate_node(state: AnalysisState) -> Dict[str, Any]:
    """Merge skill outputs, deduplicate causes, and rank by severity."""
    SEV = {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}
    progress = list(state.get("progress", []))
    logger.info("[aggregate] Aggregating results …")

    skill_outputs = state.get("skill_outputs", {})
    seen: set = set()
    root_causes: List[Dict[str, Any]] = []

    for skill_name, out in skill_outputs.items():
        cause = out.get("probable_cause", "")
        if not cause or cause.lower() in seen:
            continue
        seen.add(cause.lower())
        root_causes.append(
            {
                "source_skill": skill_name,
                "cause": cause,
                "severity": out.get("severity", "LOW"),
                "severity_rank": SEV.get(out.get("severity", "LOW"), 1),
                "issue": out.get("issue", ""),
                "evidence": out.get("supporting_evidence", []),
                "fix": out.get("suggested_fix", ""),
            }
        )

    root_causes.sort(key=lambda x: x["severity_rank"], reverse=True)

    overall = max(
        (SEV.get(o.get("severity", "LOW"), 1) for o in skill_outputs.values()),
        default=1,
    )
    overall_label = {v: k for k, v in SEV.items()}.get(overall, "LOW")

    progress.append(
        f"✓ Aggregated {len(root_causes)} unique root causes | "
        f"Overall severity: {overall_label}"
    )
    return {
        "aggregated_results": {
            "root_causes": root_causes,
            "overall_severity": overall_label,
            "primary_cause": root_causes[0] if root_causes else None,
        },
        "progress": progress,
    }


# ── Node: Timeline Builder ────────────────────────────────────────────────────

def build_timeline_node(state: AnalysisState) -> Dict[str, Any]:
    """Build a chronological timeline of failure events from logs + metrics."""
    progress = list(state.get("progress", []))
    logger.info("[timeline] Building failure timeline …")

    timeline: List[Dict[str, Any]] = []

    # Scheduled AWS events
    for ev in state.get("ec2_data", {}).get("status", {}).get("scheduled_events", []):
        timeline.append(
            {
                "timestamp": ev.get("not_before", ""),
                "type": "AWS_EVENT",
                "severity": "HIGH",
                "description": f"{ev.get('code')}: {ev.get('description')}",
                "source": "EC2 Scheduled Events",
            }
        )

    # Key log events (errors / warnings / fatal)
    ERROR_KW = {
        "CRITICAL": {"fatal", "critical", "panic", "oom", "killed", "segfault", "crash"},
        "HIGH":     {"error", "failed", "exception", "abort", "corrupt"},
        "MEDIUM":   {"warn", "warning", "timeout", "refused", "retry"},
    }

    for ev in state.get("raw_logs", {}).get("events", []):
        msg = ev.get("message", "").lower()
        sev = None
        for level, kws in ERROR_KW.items():
            if any(kw in msg for kw in kws):
                sev = level
                break
        if sev:
            timeline.append(
                {
                    "timestamp": ev.get("timestamp_str", ""),
                    "type": "LOG_EVENT",
                    "severity": sev,
                    "description": ev.get("message", "")[:200],
                    "source": ev.get("log_group", "CloudWatch Logs"),
                }
            )

    # Metric anomaly events
    def _first_breach(datapoints, threshold):
        for dp in datapoints:
            if dp.get("value", 0) >= threshold:
                return dp.get("timestamp", "")
        return ""

    metrics_data = state.get("metrics", {}).get("metrics", {})

    cpu = metrics_data.get("cpuutilization")
    if cpu and cpu["stats"]["max"] > 80:
        ts = _first_breach(cpu["datapoints"], 80)
        timeline.append(
            {
                "timestamp": ts,
                "type": "METRIC_ANOMALY",
                "severity": "CRITICAL" if cpu["stats"]["max"] > 95 else "HIGH",
                "description": f"CPU spike: {cpu['stats']['max']:.1f}%",
                "source": "CloudWatch Metrics",
            }
        )

    mem = metrics_data.get("mem_used_percent")
    if mem and mem["stats"]["max"] > 85:
        ts = _first_breach(mem["datapoints"], 85)
        timeline.append(
            {
                "timestamp": ts,
                "type": "METRIC_ANOMALY",
                "severity": "CRITICAL" if mem["stats"]["max"] > 95 else "HIGH",
                "description": f"Memory spike: {mem['stats']['max']:.1f}%",
                "source": "CloudWatch Metrics",
            }
        )

    scf = metrics_data.get("statuscheckfailed")
    if scf and scf["stats"]["max"] > 0:
        ts = _first_breach(scf["datapoints"], 1)
        timeline.append(
            {
                "timestamp": ts,
                "type": "STATUS_CHECK_FAILURE",
                "severity": "CRITICAL",
                "description": "EC2 status check failed",
                "source": "CloudWatch Metrics",
            }
        )

    # Sort chronologically (empty timestamps go last)
    def _ts_key(e):
        try:
            return datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00"))
        except Exception:
            return datetime.max

    timeline.sort(key=_ts_key)
    progress.append(f"✓ Built timeline with {len(timeline)} events")
    logger.info(f"[timeline] {len(timeline)} events")
    return {"timeline": timeline, "progress": progress}


# ── Node: Report Generator ────────────────────────────────────────────────────

def generate_report_node(state: AnalysisState) -> Dict[str, Any]:
    """Call the LLM report synthesiser and assemble the final report dict."""
    progress = list(state.get("progress", []))
    progress.append("▶ Generating final incident report via Bedrock …")
    logger.info("[report] Generating final report …")

    ec2_data = state.get("ec2_data", {})
    aggregated = state.get("aggregated_results", {})

    llm_report = run_report_generator(state)

    report = {
        # Identity
        "instance_id": state["instance_id"],
        "region": state["region"],
        "instance_info": ec2_data.get("info", {}),
        "analysis_time": datetime.utcnow().isoformat(),
        # Severity
        "overall_severity": aggregated.get("overall_severity", "UNKNOWN"),
        # LLM-generated narrative
        "executive_summary": llm_report.get("executive_summary", ""),
        "technical_summary": llm_report.get("technical_summary", ""),
        "root_cause": llm_report.get("root_cause", ""),
        "contributing_factors": llm_report.get("contributing_factors", []),
        "recommended_actions": llm_report.get("recommended_actions", []),
        "prevention_plan": llm_report.get("prevention_plan", ""),
        "estimated_impact": llm_report.get("estimated_impact", ""),
        # Raw data
        "root_causes": aggregated.get("root_causes", []),
        "skill_outputs": state.get("skill_outputs", {}),
        "timeline": state.get("timeline", []),
        "metrics_snapshot": state.get("metrics", {}),
        "log_groups_analyzed": state.get("raw_logs", {}).get("log_groups", []),
        "total_log_events": state.get("raw_logs", {}).get("total_events", 0),
        "progress_log": progress + ["✓ Report complete"],
    }

    logger.info("[report] Done")
    return {"report": report, "progress": report["progress_log"]}


# ── Graph Builder ─────────────────────────────────────────────────────────────

def create_analysis_graph():
    """Compile the LangGraph StateGraph for the EC2 debugging pipeline."""
    g = StateGraph(AnalysisState)

    g.add_node("collect_data",    collect_data_node)
    g.add_node("parallel_skills", parallel_skills_node)
    g.add_node("aggregate",       aggregate_node)
    g.add_node("build_timeline",  build_timeline_node)
    g.add_node("generate_report", generate_report_node)

    g.set_entry_point("collect_data")
    g.add_edge("collect_data",    "parallel_skills")
    g.add_edge("parallel_skills", "aggregate")
    g.add_edge("aggregate",       "build_timeline")
    g.add_edge("build_timeline",  "generate_report")
    g.add_edge("generate_report", END)

    return g.compile()


# Lazy singleton
_graph = None


def get_analysis_graph():
    global _graph
    if _graph is None:
        _graph = create_analysis_graph()
    return _graph
