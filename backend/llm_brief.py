import json
import os
from google import genai
from pydantic import BaseModel, Field


class IncidentBrief(BaseModel):
    severity: str = Field(description="LOW, MEDIUM, HIGH, or CRITICAL")
    root_cause: str = Field(description="Concise explanation of why the error spike happened")
    suspect_file: str = Field(description="Most likely file from git diff or logs")
    cited_line_numbers: list[int] = Field(description="Exact 1-based line numbers from the log file supporting the diagnosis")
    remediation_steps: list[str] = Field(description="Actionable steps to fix and verify recovery")


def generate_incident_brief(
    parsed_lines: list[dict],
    templates: list[dict],
    spike_window: dict | None,
    diff_correlation: dict,
    diff_text: str = "",
) -> dict:
    valid_line_numbers = {item["line_number"] for item in parsed_lines}
    error_line_numbers = {
        item["line_number"]
        for item in parsed_lines
        if item["level"] in {"ERROR", "CRITICAL", "FATAL", "WARN", "WARNING"}
    }

    sample_error_lines = [
        f"Line {item['line_number']} [{item['level']}]: {item['raw']}"
        for item in parsed_lines
        if item["level"] in {"ERROR", "CRITICAL", "FATAL", "WARN", "WARNING"}
    ][:20]

    top_templates = templates[:8]
    suspect_fallback = diff_correlation.get("suspect_file") or "N/A"
    error_lines = [
        item["line_number"]
        for item in parsed_lines
        if item.get("level") in {"ERROR", "CRITICAL", "FATAL"}
    ]

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set in the environment.")

    client = genai.Client(api_key=api_key)

    prompt = (
        "You are a senior SRE incident triage assistant.\n"
        "Analyze the compressed log templates, spike window, git diff correlation, and error log lines.\n"
        "Only cite line numbers that actually appear in the provided error log lines.\n\n"
        f"Spike Window: {json.dumps(spike_window)}\n"
        f"Diff Correlation: {json.dumps(diff_correlation)}\n"
        f"Top Templates: {json.dumps(top_templates)}\n"
        f"Git Diff:\n{diff_text[:2000]}\n\n"
        f"Error Log Lines:\n" + "\n".join(sample_error_lines)
    )

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
            config={
                "response_mime_type": "application/json",
                "response_schema": IncidentBrief,
                "temperature": 0.1,
            },
        )
        brief_data = json.loads(response.text)
    except Exception:
        brief_data = {
            "severity": "HIGH" if error_lines else "LOW",
            "root_cause": (
                f"Fallback heuristic brief (Gemini temporarily unavailable): "
                f"detected {len(error_lines)} error line(s) correlated with {suspect_fallback}."
            ),
            "suspect_file": suspect_fallback,
            "cited_line_numbers": error_lines[:6],
            "remediation_steps": [
                f"Inspect recent changes and hunks in {suspect_fallback}.",
                "Re-run incident triage once Gemini model capacity recovers.",
            ],
        }

    raw_citations = brief_data.get("cited_line_numbers", [])
    verified_citations = [ln for ln in raw_citations if ln in valid_line_numbers]
    error_grounded_citations = [ln for ln in verified_citations if ln in error_line_numbers]

    grounding_rate = round(
        (len(error_grounded_citations) / len(raw_citations) * 100.0) if raw_citations else 0.0,
        1,
    )

    return {
        "brief": brief_data,
        "citation_verification": {
            "claimed_count": len(raw_citations),
            "existing_line_count": len(verified_citations),
            "error_line_count": len(error_grounded_citations),
            "verified_error_lines": error_grounded_citations,
            "citation_grounding_rate_pct": grounding_rate,
        },
    }