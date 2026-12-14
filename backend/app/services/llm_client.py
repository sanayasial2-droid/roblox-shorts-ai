"""Zero-cost multi-provider LLM router (Gemini Free -> Groq Free -> Deterministic Fallback)."""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models import QuotaUsage

PT_TZ = ZoneInfo("America/Los_Angeles")


def _today_pt() -> str:
    return datetime.now(PT_TZ).strftime("%Y-%m-%d")


def _extract_json_block(text: str) -> dict[str, Any]:
    """Extract JSON object from raw model output."""
    text = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fence_match:
        text = fence_match.group(1)
    else:
        brace_start = text.find("{")
        brace_end = text.rfind("}")
        if brace_start != -1 and brace_end != -1 and brace_end > brace_start:
            text = text[brace_start : brace_end + 1]
    return json.loads(text)


class FreeLLMRouter:
    """Routes structured JSON prompts across free-tier LLMs with strict ₹0 guards."""

    def __init__(self, db: Session | None = None) -> None:
        if settings.allow_paid_apis or not settings.enforce_zero_budget:
            raise RuntimeError("Budget policy violation: paid APIs are strictly forbidden.")
        self.db = db

    def _can_use_service(self, service: str, daily_cap: int) -> bool:
        if not self.db:
            return True
        today = _today_pt()
        row = (
            self.db.query(QuotaUsage)
            .filter(QuotaUsage.usage_date == today, QuotaUsage.service_name == service)
            .first()
        )
        if not row:
            return True
        return row.requests_count < daily_cap

    def _record_usage(self, service: str, daily_cap: int, units: int = 1) -> None:
        if not self.db:
            return
        today = _today_pt()
        row = (
            self.db.query(QuotaUsage)
            .filter(QuotaUsage.usage_date == today, QuotaUsage.service_name == service)
            .first()
        )
        if not row:
            row = QuotaUsage(
                usage_date=today,
                service_name=service,
                units_used=units,
                units_limit=daily_cap,
                requests_count=1,
            )
            self.db.add(row)
        else:
            row.units_used += units
            row.requests_count += 1
            row.units_limit = daily_cap
        self.db.commit()

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        timeout_sec: float = 30.0,
    ) -> tuple[dict[str, Any] | None, str]:
        """Try Gemini Free -> Groq Free -> return (None, 'deterministic_fallback') on failure/quota."""
        # 1. Google Gemini AI Studio Free Tier
        if settings.gemini_api_key and self._can_use_service("gemini", settings.gemini_daily_request_cap):
            for model in settings.gemini_models:
                try:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                    payload = {
                        "systemInstruction": {"parts": [{"text": system_prompt}]},
                        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                        "generationConfig": {
                            "temperature": 0.75,
                            "responseMimeType": "application/json",
                        },
                    }
                    with httpx.Client(timeout=timeout_sec) as client:
                        resp = client.post(url, params={"key": settings.gemini_api_key}, json=payload)
                    if resp.status_code == 200:
                        data = resp.json()
                        raw_text = (
                            data.get("candidates", [{}])[0]
                            .get("content", {})
                            .get("parts", [{}])[0]
                            .get("text", "")
                        )
                        parsed = _extract_json_block(raw_text)
                        self._record_usage("gemini", settings.gemini_daily_request_cap, 1)
                        return parsed, f"gemini:{model}"
                except Exception:
                    continue

        # 2. Groq Free Tier (OpenAI-compatible endpoint)
        if settings.groq_api_key and self._can_use_service("groq", settings.groq_daily_request_cap):
            for model in settings.groq_models:
                try:
                    url = "https://api.groq.com/openai/v1/chat/completions"
                    headers = {
                        "Authorization": f"Bearer {settings.groq_api_key}",
                        "Content-Type": "application/json",
                    }
                    payload = {
                        "model": model,
                        "temperature": 0.75,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    }
                    with httpx.Client(timeout=timeout_sec) as client:
                        resp = client.post(url, headers=headers, json=payload)
                    if resp.status_code == 200:
                        data = resp.json()
                        raw_text = data["choices"][0]["message"]["content"]
                        parsed = _extract_json_block(raw_text)
                        self._record_usage("groq", settings.groq_daily_request_cap, 1)
                        return parsed, f"groq:{model}"
                except Exception:
                    continue

        return None, "deterministic_fallback"
