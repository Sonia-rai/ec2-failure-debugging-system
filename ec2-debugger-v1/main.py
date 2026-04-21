"""
main.py
-------
Entry point. Run from terminal:

    python main.py                          # uses default mock data
    python main.py data/mock_logs.json      # pass a specific file
"""

import sys
import json
import os
from datetime import datetime
from pipeline import run_pipeline


def load_data(filepath: str) -> dict:
    with open(filepath, "r") as f:
        return json.load(f)


def save_report(report: dict, output_dir: str = "output") -> str:
    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{output_dir}/report_{report.get('instance_id', 'unknown')}_{timestamp}.json"
    with open(filename, "w") as f:
        json.dump(report, f, indent=2)
    return filename


def print_report(report: dict):
    """Pretty-print the final report to terminal."""

    SEVERITY_COLOR = {
        "low":      "\033[92m",   # green
        "medium":   "\033[93m",   # yellow
        "high":     "\033[91m",   # red
        "critical": "\033[95m",   # magenta
    }
    RESET = "\033[0m"
    BOLD  = "\033[1m"

    severity = report.get("overall_severity", "unknown").lower()
    color    = SEVERITY_COLOR.get(severity, "")

    print("\n" + "=" * 60)
    print(f"{BOLD}  EC2 FAILURE DEBUGGING REPORT{RESET}")
    print("=" * 60)

    print(f"\n{BOLD}Instance ID    :{RESET} {report.get('instance_id')}")
    print(f"{BOLD}Instance Status:{RESET} {report.get('instance_status')}")
    print(f"{BOLD}Severity       :{RESET} {color}{severity.upper()}{RESET}")

    print(f"\n{BOLD}── SUMMARY ──{RESET}")
    print(f"  {report.get('summary', 'N/A')}")

    print(f"\n{BOLD}── ROOT CAUSE ──{RESET}")
    print(f"  {report.get('root_cause', 'N/A')}")

    print(f"\n{BOLD}── SUPPORTING EVIDENCE ──{RESET}")
    evidence = report.get("supporting_evidence", [])
    if isinstance(evidence, list):
        for item in evidence:
            print(f"  • {item}")
    else:
        print(f"  {evidence}")

    print(f"\n{BOLD}── RECOMMENDED ACTIONS ──{RESET}")
    actions = report.get("recommended_actions", [])
    if isinstance(actions, list):
        for i, action in enumerate(actions, 1):
            print(f"  {i}. {action}")
    else:
        # Sometimes the LLM returns it as a string
        print(f"  {actions}")

    print(f"\n{BOLD}── DETAILED FINDINGS ──{RESET}")
    findings = report.get("findings", {})
    skill_labels = {
        "log_summary":          "Log Summary",
        "error_classification": "Error Classification",
        "resource_analysis":    "Resource Analysis",
        "pattern_detection":    "Pattern Detection",
    }
    for key, label in skill_labels.items():
        finding = findings.get(key, {})
        if finding:
            sev    = finding.get("severity", "?")
            sev_c  = SEVERITY_COLOR.get(sev.lower(), "")
            issue  = finding.get("issue", "N/A")
            cause  = finding.get("probable_cause", "N/A")
            fix    = finding.get("suggested_fix", "N/A")
            print(f"\n  {BOLD}[{label}]{RESET}")
            print(f"    Severity : {sev_c}{sev}{RESET}")
            print(f"    Issue    : {issue}")
            print(f"    Cause    : {cause}")
            print(f"    Fix      : {fix}")

    print("\n" + "=" * 60 + "\n")


def main():
    # Determine input file
    if len(sys.argv) > 1:
        filepath = sys.argv[1]
    else:
        filepath = "data/mock_logs.json"

    if not os.path.exists(filepath):
        print(f"[ERROR] File not found: {filepath}")
        sys.exit(1)

    print(f"\n[+] Loading data from: {filepath}")
    data = load_data(filepath)

    print(f"[+] Starting analysis pipeline for instance: {data.get('instance_id', 'unknown')}\n")

    # Run the pipeline
    report = run_pipeline(data)

    # Print to terminal
    print_report(report)

    # Save JSON report
    saved_path = save_report(report)
    print(f"[+] Full report saved to: {saved_path}\n")


if __name__ == "__main__":
    main()
