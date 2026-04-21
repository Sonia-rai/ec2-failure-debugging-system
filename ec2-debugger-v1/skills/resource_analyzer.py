"""
Skill 3: Resource Analyzer
---------------------------
Looks at CPU, memory, and disk metrics and flags what's abnormal.
"""

from langchain_aws import ChatBedrock
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser


def run(llm: ChatBedrock, metrics: dict) -> dict:
    """
    Input : metrics dict — cpu_utilization_percent, memory_used_percent,
                           disk_used_percent, network_in_bytes, network_out_bytes
    Output: dict with keys — issue, severity, probable_cause,
                              supporting_evidence, suggested_fix
    """

    metrics_text = "\n".join([f"{k}: {v}" for k, v in metrics.items()])

    prompt = ChatPromptTemplate.from_template("""
You are an AWS cloud infrastructure expert.
Analyze these EC2 resource metrics and identify any abnormal values.

METRICS:
{metrics}

Normal thresholds for reference:
- CPU utilization: warning > 80%, critical > 95%
- Memory used: warning > 75%, critical > 90%
- Disk used: warning > 80%, critical > 90%

Return ONLY a valid JSON object with exactly these keys:
- issue: which resource(s) are abnormal and by how much
- severity: one of "low", "medium", "high", "critical"
- probable_cause: what resource pressure is causing the problem
- supporting_evidence: list of 2-3 specific metric values that are abnormal
- suggested_fix: concrete action to relieve the resource pressure

Return only JSON, no extra text.
""")

    chain = prompt | llm | JsonOutputParser()

    result = chain.invoke({"metrics": metrics_text})
    return result
