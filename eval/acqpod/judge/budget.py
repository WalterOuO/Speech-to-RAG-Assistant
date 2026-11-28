"""Groq quota bookkeeping (spec 5.4): per-key daily usage, and pacing under the per-minute limits.

Usage is kept per key fingerprint and UTC day in eval/results/groq_usage.json, so swapping keys starts a
fresh daily budget and the key itself is never stored. GroqMeter hooks into the judge's httpx client:
it waits before each request and records each response's token usage.
"""
import asyncio
import json
import os
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Awaitable, Callable

USAGE_PATH = Path("eval/results/groq_usage.json")
WINDOW = timedelta(seconds=60)
TPM_FRACTION = 0.9  # pace below the per-minute token limit
RPM_FRACTION = 0.8  # 24 of the 30 requests per minute


@dataclass(frozen=True)
class Limits:
    rpm: int = 30
    tpm: int = 8000
    rpd: int = 1000
    tpd: int = 200000


class UsageLedger:
    def __init__(self, path: Path = USAGE_PATH, limits: Limits = Limits()):
        self.path = Path(path)
        self.limits = limits
        self._days = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        self._recent: dict[str, list[tuple[datetime, int]]] = defaultdict(list)

    def record(self, fp: str, tokens: int, now: datetime, prompt_tokens: int = 0, cached_tokens: int = 0) -> None:
        day = self._days.setdefault(fp, {}).setdefault(now.date().isoformat(), {"requests": 0, "tokens": 0})
        day["requests"] += 1
        day["tokens"] += tokens
        if prompt_tokens or cached_tokens:  # Groq prompt caching: input tokens, and how many hit the cache
            day["prompt_tokens"] = day.get("prompt_tokens", 0) + prompt_tokens
            day["cached_tokens"] = day.get("cached_tokens", 0) + cached_tokens
        self._recent[fp].append((now, tokens))
        self._save()

    def used_today(self, fp: str, now: datetime) -> tuple[int, int]:
        day = self._days.get(fp, {}).get(now.date().isoformat(), {"requests": 0, "tokens": 0})
        return day["requests"], day["tokens"]

    def cached_today(self, fp: str, now: datetime) -> tuple[int, int]:
        """(prompt tokens, of which served from Groq's prompt cache) recorded today."""
        day = self._days.get(fp, {}).get(now.date().isoformat(), {})
        return day.get("prompt_tokens", 0), day.get("cached_tokens", 0)

    def can_start_batch(self, fp: str, est_requests: int, est_tokens: int, now: datetime,
                        margin: float = 0.2) -> bool:
        requests, tokens = self.used_today(fp, now)
        return (requests + est_requests * (1 + margin) <= self.limits.rpd
                and tokens + est_tokens * (1 + margin) <= self.limits.tpd)

    def wait_seconds(self, fp: str, now: datetime, next_tokens: int) -> float:
        """Seconds to wait before a request of about `next_tokens` tokens stays under the per-minute limits."""
        recent = [(t, n) for t, n in self._recent[fp] if now - t < WINDOW]
        self._recent[fp] = recent
        wait = 0.0
        # tokens: drop the oldest requests until the window plus this one fits
        total, i = sum(n for _, n in recent) + next_tokens, 0
        while total > self.limits.tpm * TPM_FRACTION and i < len(recent):
            total -= recent[i][1]
            wait = max(wait, (recent[i][0] + WINDOW - now).total_seconds())
            i += 1
        # requests: drop the oldest until fewer than the allowed share remain in the window
        excess = len(recent) - int(self.limits.rpm * RPM_FRACTION) + 1
        if excess > 0:
            wait = max(wait, (recent[excess - 1][0] + WINDOW - now).total_seconds())
        return wait

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(self._days, indent=1, sort_keys=True), encoding="utf-8")
        os.replace(tmp, self.path)


def _reply_text(body) -> str | None:
    """The judge's answer in a chat completion: a tool call's arguments, else the message content."""
    try:
        message = body["choices"][0]["message"]
    except (TypeError, KeyError, IndexError):
        return None
    calls = message.get("tool_calls") or []
    if calls:
        return calls[0]["function"]["arguments"]
    return message.get("content")


class GroqMeter:
    """httpx event hooks: pace each request, then record its token usage under the key's fingerprint."""

    def __init__(self, ledger: UsageLedger, fp: str, clock: Callable[[], datetime],
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep):
        self.ledger, self.fp, self.clock, self.sleep = ledger, fp, clock, sleep
        self.tokens = 0
        self.requests = 0
        self.prompt_tokens = 0
        self.cached_tokens = 0  # usage.prompt_tokens_details.cached_tokens: input served from Groq's prompt cache
        self.last_tokens = 0
        self.replies: list = []  # each judge reply's structured output (verdicts and reasons), in order

    async def on_request(self, request) -> None:
        await self.sleep(self.ledger.wait_seconds(self.fp, self.clock(), self.last_tokens))

    async def on_response(self, response) -> None:
        await response.aread()
        try:
            body = response.json()
            usage = body.get("usage") or {}
            tokens = int(usage.get("total_tokens") or 0)
            prompt = int(usage.get("prompt_tokens") or 0)
            cached = int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
        except (ValueError, AttributeError, TypeError):
            body, tokens, prompt, cached = None, 0, 0, 0  # a 429 or error body without usage still counts
        reply = _reply_text(body)
        if reply is not None:
            try:
                self.replies.append(json.loads(reply))
            except ValueError:
                self.replies.append(reply)
        self.ledger.record(self.fp, tokens, self.clock(), prompt_tokens=prompt, cached_tokens=cached)
        self.tokens += tokens
        self.prompt_tokens += prompt
        self.cached_tokens += cached
        self.requests += 1
        self.last_tokens = tokens

    def hooks(self) -> dict:
        return {"request": [self.on_request], "response": [self.on_response]}
