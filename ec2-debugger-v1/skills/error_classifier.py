"""
Skill 2: Error Classifier
--------------------------
Identifies what category of failure occurred:
OOM, disk full, CPU throttle, network issue, service crash, etc.
"""

from langchain_aws import ChatBedrock
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser


def run(llm: ChatBedrock, logs: list[str]) -> dict:
    """
    Input : list of raw log strings
    Output: dict with keys — issue, severity, probable_cause,
                              supporting_evidence, suggested_fix
    """

    logs_text = "\n".join(logs)

    prompt = ChatPromptTemplate.from_template("""
You are an expert in classifying Linux/EC2 system failures.

Given these logs, classify the failure type.

LOGS:
{logs}

Failure categories to consider:
- OOM (Out of Memory): kernel killing processes due to memory exhaustion
- DISK_FULL: no space left on device errors
- CPU_THROTTLE: sustained high CPU causing slowdowns
- SERVICE_CRASH: application or systemd service crashing/restarting
- NETWORK_ISSUE: connectivity or packet loss errors
- UNKNOWN: does not fit above categories

Return ONLY a valid JSON object with exactly these keys:
- issue: the failure category name (e.g. "OOM", "DISK_FULL") and a brief description
- severity: one of "low", "medium", "high", "critical"
- probable_cause: what triggered this failure type
- supporting_evidence: list of 2-3 specific log lines that confirm the classification
- suggested_fix: the standard fix for this failure category

Return only JSON, no extra text.
""")

    chain = prompt | llm | JsonOutputParser()

    result = chain.invoke({"logs": logs_text})
    return result
