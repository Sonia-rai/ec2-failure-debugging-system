"""
Skill 5: Fix Suggester
-----------------------
Takes all findings from other skills and produces
a prioritized, actionable list of fixes.
"""

from langchain_aws import ChatBedrock
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser


def run(llm: ChatBedrock, all_findings: list[dict]) -> dict:
    """
    Input : list of result dicts from all other skills
    Output: dict with keys — issue, severity, probable_cause,
                              supporting_evidence, suggested_fix
    """

    # Format all findings into readable text
    findings_text = ""
    for i, finding in enumerate(all_findings, 1):
        findings_text += f"\n--- Finding {i} ---\n"
        for k, v in finding.items():
            findings_text += f"{k}: {v}\n"

    prompt = ChatPromptTemplate.from_template("""
You are a senior DevOps engineer.
Based on these findings from multiple analysis agents, produce a prioritized fix plan.

FINDINGS:
{findings}

Return ONLY a valid JSON object with exactly these keys:
- issue: one-line summary of the overall situation
- severity: the highest severity across all findings — one of "low", "medium", "high", "critical"
- probable_cause: the single most likely root cause tying everything together
- supporting_evidence: list of 2-3 most compelling pieces of evidence
- suggested_fix: a numbered list of 3-5 concrete actions in priority order (most urgent first)

Return only JSON, no extra text.
""")

    chain = prompt | llm | JsonOutputParser()

    result = chain.invoke({"findings": findings_text})
    return result
