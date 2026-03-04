
import json
import os
import hashlib
from datetime import datetime
from core.models import AnalysisResult


AUDIT_DIR = os.path.join(os.path.dirname(__file__), "..", "audit_logs")


def _ensure_dir():
    os.makedirs(AUDIT_DIR, exist_ok=True)


def log_result(result: AnalysisResult, context: dict | None = None) -> str:
    """Write result to an append-only JSONL audit log. Returns the entry hash."""
    _ensure_dir()
    date_str = datetime.utcnow().strftime("%Y-%m-%d")
    log_path  = os.path.join(AUDIT_DIR, f"finshield_audit_{date_str}.jsonl")

    entry = {
        "timestamp":   result.timestamp,
        "layer":       result.layer,
        "risk_score":  result.risk_score,
        "verdict":     result.verdict,
        "summary":     result.summary,
        "context":     context or {},
    }
    entry_str   = json.dumps(entry, ensure_ascii=False)
    entry_hash  = hashlib.sha256(entry_str.encode()).hexdigest()
    entry["_hash"] = entry_hash

    with open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    return entry_hash


def read_logs(date_str: str | None = None) -> list[dict]:
    """Read audit log for a given date (default: today)."""
    _ensure_dir()
    date_str = date_str or datetime.utcnow().strftime("%Y-%m-%d")
    log_path = os.path.join(AUDIT_DIR, f"finshield_audit_{date_str}.jsonl")
    if not os.path.exists(log_path):
        return []
    with open(log_path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]