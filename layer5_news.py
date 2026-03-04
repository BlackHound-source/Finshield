
import json
import re
from core.claude_client import ClaudeClient
from core.models import AnalysisResult

SYSTEM_PROMPT = """You are FinShield Layer 5 – a financial news credibility analyst for Indian
capital markets. You fact-check financial news articles and rumours against known exchange filings,
corporate announcements, and SEBI disclosures to detect misinformation.

Given article/rumour details, return a JSON object:
- risk_score: float 0.0–1.0 (0 = credible, 1 = likely false/manipulative)
- verdict: "SAFE" | "SUSPICIOUS" | "HIGH_RISK"
- summary: one concise sentence on credibility
- details: paragraph explaining credibility assessment and specific unverifiable claims
- recommendations: list of 2-4 actionable steps
- unverified_claims: list of specific claims that could not be corroborated
- credibility_indicators: list of trust signals found (or absent)

Focus on: source domain reputation, claim verifiability vs exchange filings,
sensationalist language, anonymous sourcing, timing relative to price movements.

Respond with ONLY valid JSON."""


def analyse(
    client: ClaudeClient,
    article_title: str = "",
    source_domain: str = "",
    article_text: str = "",
    stock_symbols_mentioned: list[str] | None = None,
    author: str = "",
    publish_timestamp: str = "",
    # Cross-reference signals
    matched_exchange_filing: bool = False,
    filing_reference: str = "",
    price_movement_before_publish_pct: float = 0.0,
    source_domain_rank: int = 0,       # Alexa-style rank, 0 = unknown
    anonymous_sources: bool = False,
) -> AnalysisResult:

    stock_symbols_mentioned = stock_symbols_mentioned or []

    # Heuristic pre-score
    heuristic = 0.0
    if not matched_exchange_filing:
        heuristic += 0.30
    if anonymous_sources:
        heuristic += 0.20
    if source_domain_rank == 0 or source_domain_rank > 500_000:
        heuristic += 0.15
    if abs(price_movement_before_publish_pct) > 5:
        heuristic += 0.15
    heuristic = min(heuristic, 0.80)

    user_msg = f"""Assess the credibility of this financial news item:

Headline: {article_title}
Source Domain: {source_domain or 'Unknown'}
Author: {author or 'Anonymous'}
Published: {publish_timestamp or 'Unknown'}
Stocks Mentioned: {', '.join(stock_symbols_mentioned) or 'None'}

--- Verification Signals ---
Matched to Official Exchange Filing: {matched_exchange_filing}
Filing Reference: {filing_reference or 'None'}
Price Movement Before Article (+/-%): {price_movement_before_publish_pct:.2f}%
Source Domain Rank (lower = more reputable): {source_domain_rank or 'Unknown'}
Anonymous Sources Used: {anonymous_sources}
Pre-computed Heuristic Risk: {heuristic:.3f}

--- Article Text (truncated to 800 chars) ---
{article_text[:800] or 'Not provided'}

Produce the JSON credibility assessment."""

    raw = client.chat(SYSTEM_PROMPT, user_msg, max_tokens=700)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        data = json.loads(m.group()) if m else {}

    ai_score = float(data.get("risk_score", heuristic))
    blended  = (ai_score * 0.65) + (heuristic * 0.35)

    return AnalysisResult(
        layer="Layer 5 – News & Rumour Verification",
        risk_score=blended,
        verdict=data.get("verdict", "SUSPICIOUS"),
        summary=data.get("summary", ""),
        details=data.get("details", ""),
        recommendations=data.get("recommendations", []),
    )