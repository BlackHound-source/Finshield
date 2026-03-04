
import json
import re
from core.claude_client import ClaudeClient
from core.models import AnalysisResult

SYSTEM_PROMPT = """You are FinShield Layer 2 – an expert in mobile application security for
Indian capital markets. You identify fake or malicious trading applications that mimic legitimate
SEBI-registered brokerage platforms.

Given app metadata and permission lists, return a JSON object:
- risk_score: float 0.0–1.0
- verdict: "SAFE" | "SUSPICIOUS" | "HIGH_RISK"
- summary: one concise sentence
- details: paragraph with specific red flags found
- recommendations: list of 2-4 actionable strings
- red_flags: list of specific issues found

Evaluate: cloned UI patterns, excessive/unnecessary permissions, sideloading indicators,
no SDK registration, fake exchange connectivity, sham trading signatures.

Respond with ONLY valid JSON."""

# Permissions that are dangerous for a "trading" app
HIGH_RISK_PERMISSIONS = {
    "READ_CONTACTS", "RECORD_AUDIO", "ACCESS_FINE_LOCATION",
    "CAMERA", "READ_SMS", "RECEIVE_SMS", "SEND_SMS",
    "READ_CALL_LOG", "PROCESS_OUTGOING_CALLS",
}

def _permission_risk(permissions: list[str]) -> tuple[float, list[str]]:
    flagged = [p for p in permissions if p.upper() in HIGH_RISK_PERMISSIONS]
    score = min(len(flagged) / 4, 1.0)
    return score, flagged


def analyse(
    client: ClaudeClient,
    app_name: str = "",
    package_id: str = "",
    developer: str = "",
    store_source: str = "Google Play",
    permissions: list[str] | None = None,
    registered_sdk_id: str = "",
    exchange_connectivity: str = "",
    behavioural_notes: str = "",
) -> AnalysisResult:

    permissions = permissions or []
    perm_score, flagged_perms = _permission_risk(permissions)

    user_msg = f"""Evaluate this trading application for fraud risk:

App Name: {app_name}
Package ID: {package_id}
Developer: {developer}
Source: {store_source}
SEBI/Exchange SDK Registration ID: {registered_sdk_id or 'NOT PROVIDED'}
Exchange Connectivity Claims: {exchange_connectivity or 'Not specified'}
Permissions Requested: {', '.join(permissions) or 'None listed'}
Suspicious Permissions (pre-flagged): {', '.join(flagged_perms) or 'None'}
Permission Risk Score (pre-calc): {perm_score:.2f}
Behavioural Notes: {behavioural_notes or 'None'}

Is this app legitimate? Provide the JSON risk assessment."""

    raw = client.chat(SYSTEM_PROMPT, user_msg, max_tokens=700)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        data = json.loads(m.group()) if m else {}

    # Blend pre-computed permission risk
    ai_score = float(data.get("risk_score", 0.5))
    blended  = (ai_score * 0.7) + (perm_score * 0.3)
    data["risk_score"] = blended
    if blended >= 0.7 and data.get("verdict") == "SAFE":
        data["verdict"] = "SUSPICIOUS"

    return AnalysisResult(
        layer="Layer 2 – Malicious App Containment",
        risk_score=blended,
        verdict=data.get("verdict", "SUSPICIOUS"),
        summary=data.get("summary", ""),
        details=data.get("details", ""),
        recommendations=data.get("recommendations", []),
    )