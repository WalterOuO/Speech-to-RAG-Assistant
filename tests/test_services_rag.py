import pytest
from fastapi import HTTPException
from unittest.mock import patch
from langchain_core.documents import Document
from app.services import rag_service


def test_retrieve_defaults_rerank_candidates_then_window():
    with patch("app.services.rag_service.get_vector_store") as gvs, \
         patch("app.services.rag_service.get_scorer") as scorer, \
         patch("app.services.rag_service.rerank", return_value=["r"]) as rr, \
         patch("app.services.rag_service.expand_windows", return_value=["w"]) as ew:
        assert rag_service.retrieve("q", collection_name="c") == ["w"]
    gvs.return_value.similarity_search.assert_called_once_with("q", k=20)
    scorer.assert_called_once_with("BAAI/bge-reranker-base")
    assert rr.call_args.args[1] is gvs.return_value.similarity_search.return_value
    assert ew.call_args.args[0] == ["r"]
    assert ew.call_args.kwargs["k"] == 5 and ew.call_args.kwargs["window"] == 1


def test_retrieve_uses_top_k_and_named_collection(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "RERANK_MODEL", "")
    monkeypatch.setattr(settings, "RAG_WINDOW", 0)
    with patch("app.services.rag_service.get_vector_store") as gvs:
        docs = rag_service.retrieve("q", collection_name="c")
        gvs.assert_called_once_with("c")
        gvs.return_value.similarity_search.assert_called_once_with("q", k=5)
        assert docs is gvs.return_value.similarity_search.return_value

        rag_service.retrieve("q", k=3)
        gvs.return_value.similarity_search.assert_called_with("q", k=3)


def test_retrieve_with_window_asks_for_candidates(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "RAG_WINDOW", 1)
    monkeypatch.setattr(settings, "CHUNK_STRATEGY", "sentences")
    monkeypatch.setattr(settings, "RERANK_MODEL", "")
    with patch("app.services.rag_service.get_vector_store") as gvs, \
         patch("app.services.rag_service.expand_windows", return_value=["w"]) as ew:
        assert rag_service.retrieve("q", collection_name="c") == ["w"]
    gvs.return_value.similarity_search.assert_called_once_with("q", k=20)
    assert ew.call_args.kwargs["k"] == 5 and ew.call_args.kwargs["window"] == 1


class RecordingLLM:
    def __init__(self, answer="ok"):
        self.prompts, self.answer = [], answer

    def invoke(self, prompt):
        self.prompts.append(prompt)
        return self.answer


def test_generate_puts_chunk_ids_and_text_in_prompt():
    llm = RecordingLLM("Paris.")
    docs = [Document(page_content="Hedy fled to Paris in 1937", metadata={"chunk_id": 3})]
    assert rag_service.generate("Where did Hedy flee?", docs, llm=llm) == "Paris."
    (prompt,) = llm.prompts
    assert "[Chunk 3]" in prompt and "Hedy fled to Paris in 1937" in prompt and "Where did Hedy flee?" in prompt


def test_ask_question_no_docs():
    with patch("app.services.rag_service.retrieve", return_value=[]):
        res = rag_service.ask_question("Any question?")
    assert res["answer"] == "No relevant reference material was found in the documents."
    assert res["sources"] == []


def test_ask_question_success():
    docs = [Document(page_content="The capital of France is Paris", metadata={"source": "geo.wav"})]
    with patch("app.services.rag_service.retrieve", return_value=docs), \
         patch("app.services.rag_service.get_llm", return_value=RecordingLLM("Paris is the capital.")):
        res = rag_service.ask_question("What is the capital of France?")
    assert res["answer"] == "Paris is the capital."
    assert res["sources"][0]["filename"] == "geo.wav"


def test_ask_question_sources_carry_the_text_sent_to_the_llm():
    text = "Episode: costco\nLoss leaders being when you mark down items below your cost."
    docs = [Document(page_content=text,
                     metadata={"source_audio": "costco.mp3", "chunk_id": 3, "window": [2, 4]})]
    with patch("app.services.rag_service.retrieve", return_value=docs), \
         patch("app.services.rag_service.get_llm", return_value=RecordingLLM("Selling below cost.")):
        res = rag_service.ask_question("What is a loss leader?")
    assert res["sources"] == [{"filename": "costco.mp3", "chunk": 3, "window": [2, 4], "text": text}]


def test_ask_question_llm_error():
    docs = [Document(page_content="Some text")]
    with patch("app.services.rag_service.retrieve", return_value=docs), \
         patch("app.services.rag_service.get_llm") as gl:
        gl.return_value.invoke.side_effect = Exception("Ollama Down")
        with pytest.raises(HTTPException) as exc:
            rag_service.ask_question("q")
    assert exc.value.status_code == 500
    assert exc.value.detail == "Ollama call failed: Ollama Down"
