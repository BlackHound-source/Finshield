
import json
import os
import urllib.request
import urllib.error
from typing import Optional

ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL     = "claude-sonnet-4-20250514"
DEFAULT_MAX_TOKENS = 1024


class ClaudeClient:
    """Thin wrapper around the Anthropic /v1/messages endpoint."""

    def __init__(self, api_key: Optional[str] = None, model: str = DEFAULT_MODEL):
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        if not self.api_key:
            raise EnvironmentError(
                "ANTHROPIC_API_KEY is not set. "
                "Export it as an environment variable before running FinShield."
            )
        self.model = model

    def chat(
        self,
        system: str,
        user_message: str,
        max_tokens: int = DEFAULT_MAX_TOKENS,
    ) -> str:
        """Send a single-turn request and return the assistant text."""
        payload = json.dumps({
            "model": self.model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": user_message}],
        }).encode()

        req = urllib.request.Request(
            ANTHROPIC_API_URL,
            data=payload,
            headers={
                "Content-Type":      "application/json",
                "x-api-key":         self.api_key,
                "anthropic-version": "2023-06-01",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = json.loads(resp.read().decode())
                return body["content"][0]["text"]
        except urllib.error.HTTPError as exc:
            error_body = exc.read().decode()
            raise RuntimeError(f"Anthropic API error {exc.code}: {error_body}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Network error reaching Anthropic API: {exc.reason}") from exc