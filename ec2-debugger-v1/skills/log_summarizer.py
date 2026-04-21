"""
Skill 1: Log Summarizer
-----------------------
Takes raw log lines and condenses them into a short summary,
highlighting the most important errors and warnings.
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
You are an expert Linux system administrator.
Analyze the following EC2 system logs and produce a concise summary.

LOGS:
{logs}

Return ONLY a valid JSON object with exactly these keys:
- issue: one sentence describing what went wrong
- severity: one of "low", "medium", "high", "critical"
- probable_cause: one sentence on what likely caused the issue
- supporting_evidence: list of 2-3 specific log lines that support your conclusion
- suggested_fix: one actionable fix the engineer should try first

Return only JSON, no extra text.
""")

    chain = prompt | llm | JsonOutputParser()

    result = chain.invoke({"logs": logs_text})
    return result
