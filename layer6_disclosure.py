
import json
import re
from core.claude_client import ClaudeClient
from core.models import AnalysisResult

SYSTEM_PROMPT = """You are FinShield Layer 6 – a corporate disclosure integrity auditor for
SEBI and Indian stock exchanges. You perform longitudinal analysis of corporate filings to detect
fraudulent, misleading, or manipulative disclosures.

Given disclosure details and historical context, return a JSON object:
- risk_score: float 0.0–1.0
- verdict: "SAFE" | "SUSPICIOUS" | "HIGH_RISK"
- summary: one concise sentence
- details: paragraph explaining inconsistencies found
- recommendations: list of 2-4 actionable steps
- anomalies_detected: list of specific anomalies found
- cross_entity_conflicts: list of conflicts with counterparty disclosures

Focus on: sudden reversal of trends, unverifiable contracts/partnerships,
counterparty disclosure conflicts, timing relative to insider trading windows,
language that deviates from historical disclosure patterns.

Respond with ONLY valid JSON."""


def analyse(
    client: ClaudeClient,
    company_name: str = "",
    stock_symbol: str = "",
    disclosure_type: str = "",        # e.g. "Quarterly Results", "Material Contract"
    disclosure_text: str = "",
    # Historical context
    historical_revenue_trend: str = "",    # e.g. "declining for 3 consecutive quarters"
    historical_margin_trend: str = "",
    avg_historical_growth_pct: float = 0.0,
    disclosed_growth_pct: float = 0.0,
    # Cross-entity verification
    counterparty_name: str = "",
    counterparty_confirmed: bool | None = None,    # None = not checked
    counterparty_filing_excerpt: str = "",
    # Timing signals
    days_before_lock_in_expiry: int = -1,           # -1 = not applicable
    price_movement_post_disclosure_pct: float = 0.0,
) -> AnalysisResult:

    # Heuristic anomaly scoring
    heuristic = 0.0
    growth_delta = abs(disclosed_growth_pct - avg_historical_growth_pct)
    if growth_delta > 50:
        heuristic += 0.30
    elif growth_delta > 25:
        heuristic += 0.15
    if counterparty_confirmed is False:
        heuristic += 0.35
    if 0 <= days_before_lock_in_expiry <= 30:
        heuristic += 0.20
    heuristic = min(heuristic, 0.85)

    user_msg = f"""Audit this corporate disclosure for integrity anomalies:

Company: {company_name} ({stock_symbol})
Disclosure Type: {disclosure_type}

--- Current Disclosure (truncated 600 chars) ---
{disclosure_text[:600] or 'Not provided'}

--- Historical Context ---
Revenue Trend: {historical_revenue_trend or 'Not provided'}
Margin Trend:  {historical_margin_trend or 'Not provided'}
Historical Avg Growth: {avg_historical_growth_pct:.1f}%
Disclosed Growth This Period: {disclosed_growth_pct:.1f}%
Growth Deviation: {abs(disclosed_growth_pct - avg_historical_growth_pct):.1f} percentage points

--- Cross-Entity Verification ---
Counterparty Named: {counterparty_name or 'None'}
Counterparty Confirmed in Their Filings: {counterparty_confirmed if counterparty_confirmed is not None else 'Not checked'}
Counterparty Filing Excerpt: {counterparty_filing_excerpt or 'None'}

--- Timing Signals ---
Days Before Lock-in Expiry: {days_before_lock_in_expiry if days_before_lock_in_expiry >= 0 else 'N/A'}
Post-Disclosure Price Movement: {price_movement_post_disclosure_pct:+.2f}%
Pre-computed Heuristic Anomaly Score: {heuristic:.3f}

Produce the JSON audit assessment."""

    raw = client.chat(SYSTEM_PROMPT, user_msg, max_tokens=700)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        data = json.loads(m.group()) if m else {}

    ai_score = float(data.get("risk_score", heuristic))
    blended  = (ai_score * 0.60) + (heuristic * 0.40)

    return AnalysisResult(
        layer="Layer 6 – Corporate Disclosure Integrity",
        risk_score=blended,
        verdict=data.get("verdict", "SUSPICIOUS"),
        summary=data.get("summary", ""),
        details=data.get("details", ""),
        recommendations=data.get("recommendations", []),
    )