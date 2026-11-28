"""The RAGAS judge: openai/gpt-oss-120b on Groq through RAGAS's collections API (spec 5.4).

    python -m eval.acqpod.judge.groq ping   # one tiny request to check GROQ_API_KEY and the model

The key comes from the GROQ_API_KEY environment variable and is never written anywhere; only its
fingerprint (a hash prefix) appears in logs and usage records.
"""
import asyncio
import hashlib
import os
import re
import sys

import httpx
import ragas
from openai import AsyncOpenAI

from .cache import JudgeId

JUDGE_MODEL = "openai/gpt-oss-120b"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
REASONING_EFFORT = "low"
TEMPERATURE = 0.0
MAX_TOKENS = 4096
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
AC_WEIGHTS = [0.75, 0.25]


def judge_id() -> JudgeId:
    return JudgeId(model=JUDGE_MODEL, ragas_version=ragas.__version__, temperature=TEMPERATURE,
                   reasoning_effort=REASONING_EFFORT)


PAID_KEY_ENV = "GROQ_API_KEY_9"  # the paid key: used only by score_paid, never in the free rotation


def load_paid_key(env=os.environ) -> str | None:
    return (env.get(PAID_KEY_ENV) or "").strip() or None


def load_api_keys(env=os.environ) -> list[str]:
    """The free keys: GROQ_API_KEY_1, _2, ... in numeric order (except the paid key), then a bare
    GROQ_API_KEY; blanks and duplicates dropped."""
    numbered = sorted((int(m.group(1)), v) for k, v in env.items()
                      if k != PAID_KEY_ENV and (m := re.fullmatch(r"GROQ_API_KEY_(\d+)", k)))
    keys = []
    for value in [v for _, v in numbered] + [env.get("GROQ_API_KEY", "")]:
        value = value.strip()
        if value and value not in keys:
            keys.append(value)
    return keys


def key_fingerprint(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:12]


def make_client(api_key: str, event_hooks: dict | None = None,
                transport: httpx.AsyncBaseTransport | None = None, max_retries: int = 6) -> AsyncOpenAI:
    # the openai client retries 429s itself, honouring Groq's retry-after header
    http_client = httpx.AsyncClient(event_hooks=event_hooks or {}, transport=transport, timeout=180)
    return AsyncOpenAI(api_key=api_key, base_url=GROQ_BASE_URL, max_retries=max_retries, http_client=http_client)


def make_judge(client: AsyncOpenAI):
    from ragas.llms import llm_factory

    # RAGAS's InstructorLLM defaults to temperature 0.01 and max_tokens 1024: temperature 0 must be passed
    # explicitly, and gpt-oss spends part of max_tokens on reasoning, so 1024 truncates longer replies
    return llm_factory(JUDGE_MODEL, provider="openai", client=client, temperature=TEMPERATURE,
                       reasoning_effort=REASONING_EFFORT, max_tokens=MAX_TOKENS)


def make_embeddings():
    from ragas.embeddings import HuggingFaceEmbeddings

    return HuggingFaceEmbeddings(model=EMBEDDING_MODEL)


def make_metrics(judge, embeddings) -> dict:
    from ragas.metrics.collections import (AnswerCorrectness, ContextPrecisionWithReference, ContextRecall,
                                           Faithfulness)

    return {
        "context_precision": ContextPrecisionWithReference(llm=judge),
        "context_recall": ContextRecall(llm=judge),
        "faithfulness": Faithfulness(llm=judge),
        "answer_correctness": AnswerCorrectness(llm=judge, embeddings=embeddings, weights=list(AC_WEIGHTS)),
    }


async def _ping(api_key: str) -> None:
    client = make_client(api_key)
    reply = await client.chat.completions.create(
        model=JUDGE_MODEL, messages=[{"role": "user", "content": "Reply with OK"}],
        temperature=TEMPERATURE, reasoning_effort=REASONING_EFFORT)
    print(f"model={reply.model} reply={reply.choices[0].message.content!r} "
          f"total_tokens={reply.usage.total_tokens} key={key_fingerprint(api_key)}")


def main(argv: list[str]) -> int:
    if argv != ["ping"]:
        print(__doc__)
        return 2
    keys = load_api_keys()
    if not keys:
        print("no Groq key: add GROQ_API_KEY_1=<your key> (and _2, _3, ...) to .env in the repo root")
        return 2
    failed = 0
    for i, key in enumerate(keys, start=1):
        try:
            asyncio.run(_ping(key))
        except Exception as e:  # report every key, then fail
            failed += 1
            print(f"key #{i} {key_fingerprint(key)} failed: {type(e).__name__}: {e}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
