"""RAGAS score cache with three independent keys (spec 5.4).

Each key hashes exactly the inputs its metrics depend on, plus the judge identity, so a change that
leaves those inputs alone reuses the stored score instead of spending Groq quota:
- retrieval (Context Precision + Context Recall): question, ranked contexts, reference, judge
- faithfulness: question, ranked contexts, generated answer, judge
- correctness (Answer Correctness): question, generated answer, reference, judge, embedding model
"""
import hashlib
import json
import math
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

CACHE_PATH = Path("eval/results/eval_cache.json")


@dataclass(frozen=True)
class JudgeId:
    model: str
    ragas_version: str
    temperature: float
    reasoning_effort: str


def _key(kind: str, *parts) -> str:
    # a JSON array keeps field boundaries unambiguous; ensure_ascii=False hashes the text as written
    return hashlib.sha256(json.dumps([kind, *parts], ensure_ascii=False).encode("utf-8")).hexdigest()


def retrieval_key(question: str, contexts: list[str], reference: str, judge: JudgeId) -> str:
    return _key("retrieval", question, list(contexts), reference, asdict(judge))


def faithfulness_key(question: str, contexts: list[str], answer: str, judge: JudgeId) -> str:
    return _key("faithfulness", question, list(contexts), answer, asdict(judge))


def correctness_key(question: str, answer: str, reference: str, judge: JudgeId, embedding_model: str) -> str:
    return _key("correctness", question, answer, reference, asdict(judge), embedding_model)


class EvalCache:
    def __init__(self, path: Path = CACHE_PATH):
        self.path = Path(path)
        self._data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def get(self, key: str) -> dict[str, float] | None:
        entry = self._data.get(key)
        return dict(entry["scores"]) if entry else None

    def get_entry(self, key: str) -> dict | None:
        """The stored scores plus whatever details (usage, judge replies) were saved with them."""
        entry = self._data.get(key)
        return {"scores": dict(entry["scores"]), "details": entry.get("details", {})} if entry else None

    def put(self, key: str, scores: dict[str, float], details: dict | None = None) -> None:
        if any(math.isnan(v) for v in scores.values()):
            raise ValueError(f"refusing to cache NaN scores: {scores}")
        self._data[key] = {"scores": dict(scores), "scored_at": datetime.now(timezone.utc).isoformat()}
        if details is not None:
            self._data[key]["details"] = details
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(self._data, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
        os.replace(tmp, self.path)
