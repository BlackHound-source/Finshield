

import re
from core.claude_client import ClaudeClient
from core.models import AnalysisResult

# SEBI-mandated @valid category suffixes
VALID_CATEGORY_SUFFIXES = {".brk", ".mf", ".ia", ".ra", ".dep", ".cc", ".kra"}

SYSTEM_PROMPT = """You are FinShield Layer 1 – an expert SEBI compliance AI specializing in
investment advisor verification and UPI fraud detection for Indian capital markets.

Your job: analyse the provided advisor/offer details and return a JSON object with these exact keys:
- risk_score: float 0.0–1.0
- verdict: one of "SAFE" | "SUSPICIOUS" | "HIGH_RISK"
- summary: one concise sentence
- details: paragraph explaining your reasoning
- recommendations: list of 2-4 actionable strings

Focus on: fake/unregistered intermediaries, fraudulent UPI handles, guaranteed-return promises,
unrealistic ROI claims, missing SEBI registration numbers, and pressure tactics.

Respond with ONLY valid JSON, no markdown fences."""


def _validate_upi_handle(handle: str) -> tuple[bool, str]:
    """Local rule-based UPI handle check (pre-filter before AI)."""
    if not handle:
        return False, "No UPI handle provided"
    if "@valid" not in handle.lower():
        return False, "Handle does not contain the mandatory '@valid' suffix"
    suffix_match = re.search(r"\.(brk|mf|ia|ra|dep|cc|kra)", handle.lower())
    if not suffix_match:
        return False, f"Missing SEBI category identifier. Valid suffixes: {VALID_CATEGORY_SUFFIXES}"
    return True, f"Handle structure OK – category: .{suffix_match.group(1)}"


def analyse(
    client: ClaudeClient,
    advisor_name: str = "",
    sebi_reg_number: str = "",
    upi_handle: str = "",
    offer_text: str = "",
    promised_return_pct: float = 0.0,
) -> AnalysisResult:
    """Run Layer 1 analysis and return an AnalysisResult."""

    upi_ok, upi_msg = _validate_upi_handle(upi_handle)

    user_msg = f"""Analyse this investment advisor/offer for fraud risk:

Advisor Name: {advisor_name or 'Not provided'}
SEBI Registration: {sebi_reg_number or 'Not provided'}
UPI Handle: {upi_handle or 'Not provided'}
UPI Pre-check: {upi_msg}
Investment Offer Text: {offer_text or 'Not provided'}
Promised Return: {promised_return_pct}% per annum
SEBI Benchmark (Nifty 50 long-run avg): ~12% p.a.

Flag any red flags and produce the JSON risk assessment."""

    import json
    raw = client.chat(SYSTEM_PROMPT, user_msg, max_tokens=700)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        # Fallback: extract JSON block if model wraps it
        import re as _re
        m = _re.search(r"\{.*\}", raw, _re.DOTALL)
        data = json.loads(m.group()) if m else {}

    # Merge UPI structural failure into risk score
    if not upi_ok:
        data["risk_score"] = max(data.get("risk_score", 0.5), 0.7)
        if data.get("verdict") == "SAFE":
            data["verdict"] = "SUSPICIOUS"

    return AnalysisResult(
        layer="Layer 1 – Advisor & Offer Verification",
        risk_score=float(data.get("risk_score", 0.5)),
        verdict=data.get("verdict", "SUSPICIOUS"),
        summary=data.get("summary", ""),
        details=data.get("details", ""),
        recommendations=data.get("recommendations", []),
    )