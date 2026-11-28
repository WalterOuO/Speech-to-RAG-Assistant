import asyncio
from datetime import datetime, timedelta, timezone

import httpx

from eval.acqpod.judge.budget import GroqMeter, UsageLedger
from eval.acqpod.judge.groq import make_client

T0 = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)


def _ledger(tmp_path):
    return UsageLedger(tmp_path / "groq_usage.json")


def test_can_start_batch_respects_daily_tokens_with_margin(tmp_path):
    led = _ledger(tmp_path)
    led.record("aaa", 160_000, T0)
    assert not led.can_start_batch("aaa", 10, 40_000, T0)  # 160k + 40k * 1.2 = 208k > 200k
    assert led.can_start_batch("aaa", 10, 40_000, T0, margin=0)


def test_can_start_batch_respects_daily_requests(tmp_path):
    led = _ledger(tmp_path)
    for _ in range(950):
        led.record("aaa", 1, T0)
    assert not led.can_start_batch("aaa", 50, 100, T0)


def test_day_rolls_over_at_utc_midnight(tmp_path):
    led = _ledger(tmp_path)
    led.record("aaa", 500, datetime(2026, 11, 28, 23, 59, tzinfo=timezone.utc))
    assert led.used_today("aaa", datetime(2026, 11, 29, 0, 1, tzinfo=timezone.utc)) == (0, 0)


def test_wait_for_tpm_and_rpm(tmp_path):
    led = _ledger(tmp_path)
    led.record("aaa", 6_000, T0)
    assert led.wait_seconds("aaa", T0 + timedelta(seconds=10), 2_000) > 0
    assert led.wait_seconds("aaa", T0 + timedelta(seconds=61), 2_000) == 0

    led2 = UsageLedger(tmp_path / "other.json")
    for i in range(24):
        led2.record("bbb", 1, T0 + timedelta(seconds=i))
    assert led2.wait_seconds("bbb", T0 + timedelta(seconds=30), 1) > 0
    assert led2.wait_seconds("bbb", T0 + timedelta(seconds=90), 1) == 0


def test_ledger_tracks_keys_separately_and_never_stores_key(tmp_path):
    led = _ledger(tmp_path)
    led.record("aaa", 100, T0)
    led.record("bbb", 7, T0)
    led.record("bbb", 3, T0)
    reloaded = _ledger(tmp_path)
    assert reloaded.used_today("aaa", T0) == (1, 100)
    assert reloaded.used_today("bbb", T0) == (2, 10)
    assert "gsk_" not in (tmp_path / "groq_usage.json").read_text(encoding="utf-8")


class _SpyLedger(UsageLedger):
    def wait_seconds(self, fp, now, next_tokens):
        self.asked.append(next_tokens)
        return 1.5


def test_meter_records_usage_through_client(tmp_path):
    led = _SpyLedger(tmp_path / "groq_usage.json")
    led.asked = []
    slept = []

    async def fake_sleep(seconds):
        slept.append(seconds)

    meter = GroqMeter(led, "aaa", clock=lambda: T0, sleep=fake_sleep)
    totals = iter([100, 250])

    def handler(request):
        return httpx.Response(200, json={"id": "x", "object": "chat.completion", "created": 0, "model": "m",
                                         "choices": [{"index": 0, "finish_reason": "stop",
                                                      "message": {"role": "assistant", "content": "ok"}}],
                                         "usage": {"prompt_tokens": 1, "completion_tokens": 1,
                                                   "total_tokens": next(totals)}})

    client = make_client("k", event_hooks=meter.hooks(), transport=httpx.MockTransport(handler))

    async def two_requests():
        for _ in range(2):
            await client.chat.completions.create(model="m", messages=[{"role": "user", "content": "hi"}])

    asyncio.run(two_requests())
    assert (meter.tokens, meter.requests) == (350, 2)
    assert led.used_today("aaa", T0) == (2, 350)
    # before each request the meter sleeps for the ledger's wait, estimating with the previous request's tokens
    assert slept == [1.5, 1.5]
    assert led.asked == [0, 100]


def test_meter_records_groq_cached_prompt_tokens(tmp_path):
    led = _ledger(tmp_path)

    async def no_sleep(seconds):
        pass

    meter = GroqMeter(led, "aaa", clock=lambda: T0, sleep=no_sleep)
    usages = iter([{"prompt_tokens": 1000, "completion_tokens": 50, "total_tokens": 1050,
                    "prompt_tokens_details": {"cached_tokens": 768}},
                   {"prompt_tokens": 900, "completion_tokens": 40, "total_tokens": 940}])

    def handler(request):
        return httpx.Response(200, json={"id": "x", "object": "chat.completion", "created": 0, "model": "m",
                                         "choices": [{"index": 0, "finish_reason": "stop",
                                                      "message": {"role": "assistant", "content": "ok"}}],
                                         "usage": next(usages)})

    client = make_client("k", event_hooks=meter.hooks(), transport=httpx.MockTransport(handler))

    async def two():
        for _ in range(2):
            await client.chat.completions.create(model="m", messages=[{"role": "user", "content": "hi"}])

    asyncio.run(two())
    assert (meter.tokens, meter.prompt_tokens, meter.completion_tokens, meter.cached_tokens) == (1990, 1900, 90, 768)
    assert led.used_today("aaa", T0) == (2, 1990)  # the daily budget still counts every token
    assert led.token_breakdown_today("aaa", T0) == {"prompt_tokens": 1900, "completion_tokens": 90,
                                                    "cached_tokens": 768}
    assert _ledger(tmp_path).token_breakdown_today("aaa", T0)["cached_tokens"] == 768


def test_meter_keeps_each_judge_reply(tmp_path):
    led = _ledger(tmp_path)

    async def no_sleep(seconds):
        pass

    meter = GroqMeter(led, "aaa", clock=lambda: T0, sleep=no_sleep)
    replies = iter([{"content": '{"verdict": 1, "reason": "stated in context"}'},
                    {"content": None, "tool_calls": [{"id": "t", "type": "function", "function": {
                        "name": "out", "arguments": '{"statements": ["a"]}'}}]},
                    {"content": "not json"}])

    def handler(request):
        message = {"role": "assistant", **next(replies)}
        return httpx.Response(200, json={"id": "x", "object": "chat.completion", "created": 0, "model": "m",
                                         "choices": [{"index": 0, "finish_reason": "stop", "message": message}],
                                         "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})

    client = make_client("k", event_hooks=meter.hooks(), transport=httpx.MockTransport(handler))

    async def three():
        for _ in range(3):
            await client.chat.completions.create(model="m", messages=[{"role": "user", "content": "hi"}])

    asyncio.run(three())
    assert meter.replies == [{"verdict": 1, "reason": "stated in context"}, {"statements": ["a"]}, "not json"]
