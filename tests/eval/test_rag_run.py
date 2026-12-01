from types import SimpleNamespace

import pytest
from langchain_core.documents import Document

from eval.acqpod.rag.run import require_collection, run_questions


class FakeClient:
    def __init__(self, points):
        self.points = points

    def collection_exists(self, name):
        return self.points is not None

    def count(self, name, exact=True):
        return SimpleNamespace(count=self.points)


def test_require_collection_rejects_missing_and_empty():
    with pytest.raises(ValueError, match="does not exist"):
        require_collection(FakeClient(None), "acqpod_x")
    with pytest.raises(ValueError, match="empty"):
        require_collection(FakeClient(0), "acqpod_x")
    assert require_collection(FakeClient(1), "acqpod_x") == 1


QUESTIONS = [SimpleNamespace(qid="q01", question="When did Airbnb IPO?")]


def _retrieve(question):
    return [Document(page_content="first chunk", metadata={"source_audio": "airbnb.mp3", "chunk_id": 3}),
            Document(page_content="second chunk", metadata={"source": "visa.mp3", "chunk_id": 7})]


def test_run_questions_records_ranked_contexts_and_answer():
    rows = run_questions(QUESTIONS, _retrieve, lambda q, docs: f"answer from {len(docs)}", k=5)
    assert rows == [{"qid": "q01", "question": "When did Airbnb IPO?",
                     "contexts": [{"rank": 1, "source": "airbnb", "chunk_id": 3, "text": "first chunk"},
                                  {"rank": 2, "source": "visa", "chunk_id": 7, "text": "second chunk"}],
                     "answer": "answer from 2"}]


def test_no_generate_leaves_answer_null():
    rows = run_questions(QUESTIONS, _retrieve, None, k=5)
    assert rows[0]["answer"] is None and len(rows[0]["contexts"]) == 2
