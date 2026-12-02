import pytest
from unittest.mock import patch, MagicMock
import requests

# Since streamlit is usually run as a script, we test the logic functions
# We inject streamlit as a mock to avoid importing the full streamlit lib in CI
with patch.dict("sys.modules", {"streamlit": MagicMock()}):
    from frontend import resolve_filename, wait_for_backend, fetch_status, is_finished, source_label

def test_resolve_filename():
    # Exact match
    assert resolve_filename("test.wav") == ["test.wav"]
    # Priority match
    assert resolve_filename("test") == ["test.wav", "test.mp3", "test.m4a"]
    # Empty
    assert resolve_filename("") == []
    assert resolve_filename("   ") == []

def test_wait_for_backend_ready():
    with patch("requests.get") as mock_get:
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = {"messages": [], "ready": True}

        # We need to mock st.empty() etc via a mock streamlit
        with patch("frontend.st") as mock_st:
            assert wait_for_backend() is True

def test_wait_for_backend_not_ready():
    with patch("requests.get") as mock_get:
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = {"messages": ["loading..."], "ready": False}

        # To prevent infinite loop in test, we patch the loop to break after 1 iteration
        # or mock time.sleep to fail
        with patch("frontend.st") as mock_st, patch("time.sleep", side_effect=InterruptedError):
            with pytest.raises(InterruptedError):
                wait_for_backend()


def test_is_finished():
    assert is_finished("completed") is True
    assert is_finished("failed: CUDA out of memory") is True
    assert is_finished("processing") is False
    assert is_finished(None) is False


def test_fetch_status_returns_status():
    with patch("requests.get") as mock_get:
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = {"filename": "a.mp3", "status": "processing"}
        assert fetch_status("a.mp3") == "processing"
        assert mock_get.call_args.args[0].endswith("/speech/status/a.mp3")


def test_fetch_status_none_when_missing_or_down():
    with patch("requests.get") as mock_get:
        mock_get.return_value.status_code = 404
        assert fetch_status("a.mp3") is None
    with patch("requests.get", side_effect=requests.ConnectionError):
        assert fetch_status("a.mp3") is None


def test_source_label():
    assert source_label({"filename": "c.mp3", "chunk": 3, "window": [2, 4]}) == "c.mp3（Chunk 2–4，命中 Chunk 3）"
    assert source_label({"filename": "c.mp3", "chunk": 0, "window": [0, 0]}) == "c.mp3（Chunk 0）"
    assert source_label({"filename": "c.mp3", "chunk": 5}) == "c.mp3（Chunk 5）"
