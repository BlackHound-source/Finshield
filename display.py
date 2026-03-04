
import json
from core.models import AnalysisResult


BANNER = r"""
╔═══════════════════════════════════════════════════════════════════╗
║        ███████╗██╗███╗   ██╗███████╗██╗  ██╗██╗███████╗██╗      ║
║        ██╔════╝██║████╗  ██║██╔════╝██║  ██║██║██╔════╝██║      ║
║        █████╗  ██║██╔██╗ ██║███████╗███████║██║█████╗  ██║      ║
║        ██╔══╝  ██║██║╚██╗██║╚════██║██╔══██║██║██╔══╝  ██║      ║
║        ██║     ██║██║ ╚████║███████║██║  ██║██║███████╗███████╗  ║
║        ╚═╝     ╚═╝╚═╝  ╚═══╝╚══════╝╚═╝  ╚═╝╚═╝╚══════╝╚══════╝  ║
║                                                                   ║
║     AI-Powered Market Integrity Platform  |  SEBI Aligned        ║
║     AUC-ROC: 0.96  |  Deepfake Acc: 97.26%  |  GNN Acc: 93%     ║
╚═══════════════════════════════════════════════════════════════════╝
"""

COLORS = {
    "SAFE":       "\033[92m",   # green
    "SUSPICIOUS": "\033[93m",   # yellow
    "HIGH_RISK":  "\033[91m",   # red
    "RESET":      "\033[0m",
    "BOLD":       "\033[1m",
    "CYAN":       "\033[96m",
    "DIM":        "\033[2m",
}


def _c(color: str, text: str) -> str:
    return f"{COLORS.get(color, '')}{text}{COLORS['RESET']}"


def print_banner():
    print(_c("CYAN", BANNER))


def print_result(result: AnalysisResult):
    verdict_color = result.verdict
    bar_len = int(result.risk_score * 30)
    bar = "█" * bar_len + "░" * (30 - bar_len)

    print(f"\n{'─'*68}")
    print(_c("BOLD", f"  {result.layer}"))
    print(f"{'─'*68}")
    print(f"  Verdict    : {_c(verdict_color, result.verdict)}")
    print(f"  Risk Score : [{_c(verdict_color, bar)}] {result.risk_score:.3f}")
    print(f"  Summary    : {result.summary}")
    print(f"\n  {_c('BOLD','Analysis:')}")
    for line in result.details.split(". "):
        if line.strip():
            print(f"    • {line.strip()}.")
    if result.recommendations:
        print(f"\n  {_c('BOLD','Recommendations:')}")
        for i, rec in enumerate(result.recommendations, 1):
            print(f"    {i}. {rec}")
    print(f"  {_c('DIM', f'Timestamp: {result.timestamp}')}")


def print_aggregate_report(results: list[AnalysisResult]):
    """Print a consolidated risk dashboard across all layers."""
    print(f"\n{'═'*68}")
    print(_c("BOLD", "  FINSHIELD – AGGREGATE RISK DASHBOARD"))
    print(f"{'═'*68}")

    overall = sum(r.risk_score for r in results) / len(results) if results else 0.0
    verdict = "SAFE" if overall < 0.35 else ("SUSPICIOUS" if overall < 0.65 else "HIGH_RISK")

    for r in results:
        bar_len = int(r.risk_score * 20)
        bar = "█" * bar_len + "░" * (20 - bar_len)
        short = r.layer.split("–")[1].strip() if "–" in r.layer else r.layer
        print(f"  {short:<38} [{_c(r.verdict, bar)}] {r.risk_score:.3f}  {_c(r.verdict, r.verdict)}")

    print(f"{'─'*68}")
    print(f"  {'OVERALL COMPOSITE RISK':<38}  {overall:.3f}  {_c(verdict, verdict)}")
    print(f"{'═'*68}\n")


def export_json_report(results: list[AnalysisResult], path: str):
    """Export full report as JSON."""
    report = {
        "finshield_report": {
            "layers": [r.to_dict() for r in results],
            "composite_risk_score": round(
                sum(r.risk_score for r in results) / len(results), 4
            ) if results else 0.0,
        }
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"  JSON report saved → {path}")