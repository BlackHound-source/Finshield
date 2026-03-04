

import json
import re
from core.claude_client import ClaudeClient
from core.models import AnalysisResult

SYSTEM_PROMPT = """You are FinShield Layer 3 – a synthetic media forensics expert trained on
deepfake detection for Indian financial markets. You interpret feature signals extracted by
a CNN-RNN pipeline (ResNet spatial + LSTM temporal) to determine if a video/audio is AI-generated.

Given the extracted forensic signals, return a JSON object:
- risk_score: float 0.0–1.0 (probability content is synthetic/deepfake)
- verdict: "SAFE" | "SUSPICIOUS" | "HIGH_RISK"
- summary: one concise sentence
- details: forensic reasoning paragraph
- recommendations: list of 2-4 actionable steps
- forensic_flags: list of specific signals detected

Target benchmark: 97.26% deepfake detection accuracy (Celeb-DF standard).

Respond with ONLY valid JSON."""


def analyse(
    client: ClaudeClient,
    content_title: str = "",
    source_url: str = "",
    claimed_speaker: str = "",
    # CNN spatial signals (would come from ResNet in production)
    pixel_inconsistency_score: float = 0.0,   # 0–1
    face_boundary_artifacts: bool = False,
    unnatural_blinking_rate: bool = False,
    # LSTM temporal signals
    temporal_inconsistency_score: float = 0.0, # 0–1
    audio_cadence_anomaly: bool = False,
    background_noise_synthetic: bool = False,
    # PKI / provenance
    digital_signature_present: bool = False,
    blockchain_hash: str = "",
    content_description: str = "",
) -> AnalysisResult:

    # Heuristic pre-score from extracted features
    feature_score = (
        pixel_inconsistency_score * 0.30 +
        temporal_inconsistency_score * 0.25 +
        (0.15 if face_boundary_artifacts else 0.0) +
        (0.10 if unnatural_blinking_rate else 0.0) +
        (0.10 if audio_cadence_anomaly else 0.0) +
        (0.10 if background_noise_synthetic else 0.0)
    )

    user_msg = f"""Analyse this media content for deepfake / synthetic media fraud:

Content Title: {content_title}
Source URL: {source_url or 'Unknown'}
Claimed Speaker/Subject: {claimed_speaker or 'Unknown'}

--- CNN Spatial Signals (ResNet) ---
Pixel Inconsistency Score: {pixel_inconsistency_score:.3f}
Face Boundary Artifacts: {face_boundary_artifacts}
Unnatural Blinking Rate: {unnatural_blinking_rate}

--- LSTM Temporal Signals ---
Temporal Inconsistency Score: {temporal_inconsistency_score:.3f}
Audio Cadence Anomaly: {audio_cadence_anomaly}
Synthetic Background Noise: {background_noise_synthetic}

--- Provenance ---
C-Suite PKI Digital Signature: {'VERIFIED' if digital_signature_present else 'ABSENT'}
Blockchain Hash: {blockchain_hash or 'None'}

Pre-computed Feature Risk Score: {feature_score:.3f}
Human Description: {content_description or 'None provided'}

Provide forensic deepfake risk assessment as JSON."""

    raw = client.chat(SYSTEM_PROMPT, user_msg, max_tokens=700)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        data = json.loads(m.group()) if m else {}

    # PKI override: if signature absent on high-stakes content, raise floor
    ai_score = float(data.get("risk_score", feature_score))
    if not digital_signature_present:
        ai_score = max(ai_score, 0.35)

    blended = (ai_score * 0.6) + (feature_score * 0.4)

    return AnalysisResult(
        layer="Layer 3 – Synthetic Media Forensics",
        risk_score=blended,
        verdict=data.get("verdict", "SUSPICIOUS"),
        summary=data.get("summary", ""),
        details=data.get("details", ""),
        recommendations=data.get("recommendations", []),
    )