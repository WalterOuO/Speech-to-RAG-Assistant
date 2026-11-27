import pytest
from fastapi import HTTPException
from unittest.mock import patch, MagicMock
from langchain_core.documents import Document
from app.services import rag_service


def _mock_retriever(docs):
    retriever = MagicMock()
    retriever.invoke.return_value = docs
    return retriever


def test_build_hybrid_retriever_asks_vector_store_for_top_5():
    with patch("app.services.rag_service.vector_store") as mock_vs:
        retriever = rag_service.build_hybrid_retriever()

    mock_vs.as_retriever.assert_called_once_with(search_kwargs={"k": 5})
    assert retriever is mock_vs.as_retriever.return_value


def test_ask_question_no_docs():
    with patch("app.services.rag_service.build_hybrid_retriever", return_value=_mock_retriever([])):
        res = rag_service.ask_question("Any question?")
        assert res["answer"] == "No relevant reference material was found in the documents."
        assert res["sources"] == []


def test_ask_question_success():
    docs = [Document(page_content="The capital of France is Paris", metadata={"source": "geo.wav"})]
    with patch("app.services.rag_service.build_hybrid_retriever", return_value=_mock_retriever(docs)), \
         patch("app.services.rag_service.llm") as mock_llm:
        mock_llm.invoke.return_value = "Paris is the capital."

        res = rag_service.ask_question("What is the capital of France?")
        assert res["answer"] == "Paris is the capital."
        assert res["sources"][0]["filename"] == "geo.wav"


def test_ask_question_llm_error():
    docs = [Document(page_content="Some text")]
    with patch("app.services.rag_service.build_hybrid_retriever", return_value=_mock_retriever(docs)), \
         patch("app.services.rag_service.llm") as mock_llm:
        mock_llm.invoke.side_effect = Exception("Ollama Down")

        with pytest.raises(HTTPException) as exc:
            rag_service.ask_question("q")
        assert exc.value.status_code == 500
        assert exc.value.detail == "Ollama call failed: Ollama Down"
