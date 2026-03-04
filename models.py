

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class AnalysisResult:
    layer: str
    risk_score: float          # 0.0 (clean) → 1.0 (high risk)
    verdict: str               # SAFE / SUSPICIOUS / HIGH_RISK
    summary: str
    details: str
    recommendations: list[str] = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"))

    def color_verdict(self) -> str:
        colors = {"SAFE": "\033[92m", "SUSPICIOUS": "\033[93m", "HIGH_RISK": "\033[91m"}
        reset = "\033[0m"
        return f"{colors.get(self.verdict, '')}{self.verdict}{reset}"

    def to_dict(self) -> dict:
        return {
            "layer":           self.layer,
            "risk_score":      round(self.risk_score, 4),
            "verdict":         self.verdict,
            "summary":         self.summary,
            "details":         self.details,
            "recommendations": self.recommendations,
            "timestamp":       self.timestamp,
        }