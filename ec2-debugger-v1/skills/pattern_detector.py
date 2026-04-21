"""
Skill 4: Pattern Detector
--------------------------
Finds repeated errors, crash loops, escalating warnings,
or any anomalies in the log sequence.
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
You are an expert in detecting failure patterns in system logs.

Analyze the following logs and look for:
- Repeated identical errors (crash loops)
- Escalating warnings that lead to a failure
- Cascading failures (one failure triggering another)
- Any anomalies in the sequence of events

LOGS:
{logs}

Return ONLY a valid JSON object with exactly these keys:
- issue: describe the pattern found (e.g. "crash loop detected", "cascading OOM + disk failure")
- severity: one of "low", "medium", "high", "critical"
- probable_cause: what is driving the pattern
- supporting_evidence: list of 2-4 log lines showing the pattern clearly
- suggested_fix: how to break this pattern

Return only JSON, no extra text.
""")

    chain = prompt | llm | JsonOutputParser()

    result = chain.invoke({"logs": logs_text})
    return result
