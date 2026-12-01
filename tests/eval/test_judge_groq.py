import asyncio
import json

import httpx
import ragas

from eval.acqpod.judge.groq import (GROQ_BASE_URL, JUDGE_MODEL, judge_id, key_fingerprint, load_api_keys,
                                    make_client, make_judge, make_metrics)


class _StubEmbeddings:
    """Stands in for bge-small; these tests never compute a similarity."""


def _completion(content: str) -> dict:
    return {"id": "x", "object": "chat.completion", "created": 0, "model": JUDGE_MODEL,
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}


def _capture():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_completion('{"statements": []}'))

    return seen, httpx.MockTransport(handler)


def _faithfulness_once(transport):
    client = make_client("k", transport=transport)
    metric = make_metrics(make_judge(client), embeddings=_StubEmbeddings())["faithfulness"]
    try:
        asyncio.run(metric.ascore(user_input="q", response="a", retrieved_contexts=["c"]))
    except Exception:
        pass  # the canned reply need not parse; only the outgoing requests are checked


def test_every_request_carries_temperature_zero_and_reasoning_effort():
    seen, transport = _capture()
    _faithfulness_once(transport)
    assert seen
    for request in seen:
        body = json.loads(request.content)
        assert body["model"] == "openai/gpt-oss-120b"
        assert body["temperature"] == 0
        assert body["reasoning_effort"] == "low"


def test_requests_allow_long_judge_replies():
    # gpt-oss counts its reasoning against max_tokens; too small a cap truncates the structured reply
    seen, transport = _capture()
    _faithfulness_once(transport)
    for request in seen:
        body = json.loads(request.content)
        assert body.get("max_tokens", body.get("max_completion_tokens")) == 4096


def test_requests_go_to_groq_base_url():
    seen, transport = _capture()
    _faithfulness_once(transport)
    assert seen and all(str(r.url).startswith(GROQ_BASE_URL + "/") for r in seen)


def test_make_metrics_names_and_weights():
    _, transport = _capture()
    metrics = make_metrics(make_judge(make_client("k", transport=transport)), embeddings=_StubEmbeddings())
    assert set(metrics) == {"context_precision", "context_recall", "faithfulness", "answer_correctness"}
    assert type(metrics["context_precision"]).__name__ == "ContextPrecisionWithReference"
    assert metrics["answer_correctness"].weights == [0.75, 0.25]


def test_load_api_keys_orders_numbered_and_dedupes():
    env = {"GROQ_API_KEY_2": "b", "GROQ_API_KEY_10": "d", "GROQ_API_KEY_1": "a", "GROQ_API_KEY": "a",
           "GROQ_API_KEY_3": " ", "OTHER": "x"}
    assert load_api_keys(env) == ["a", "b", "d"]
    assert load_api_keys({"GROQ_API_KEY": "only"}) == ["only"]
    assert load_api_keys({}) == []


def test_fingerprint_hides_key():
    fp = key_fingerprint("gsk_abc")
    assert len(fp) == 12 and "gsk_abc" not in fp


def test_judge_id_uses_installed_ragas():
    j = judge_id()
    assert j.ragas_version == ragas.__version__
    assert (j.model, j.temperature, j.reasoning_effort) == ("openai/gpt-oss-120b", 0.0, "low")
