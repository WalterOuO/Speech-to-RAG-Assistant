import io
import os
import wave

import pytest
from fastapi import HTTPException
from unittest.mock import patch, MagicMock
from app.services import speech_service


class NoWholeRead(io.BytesIO):
    """An upload body that refuses to be read in one piece: the service must stream it to disk."""
    def read(self, size=-1):
        if size is None or size < 0:
            raise AssertionError("upload read into memory in one piece")
        return super().read(size)


class FakeUploadFile:
    def __init__(self, filename, content):
        self.filename = filename
        self.file = NoWholeRead(content)


def saved(name):
    return os.path.join(speech_service.UPLOAD_AUDIO_DIR, name)


def test_upload_audio_bad_extension():
    file = FakeUploadFile("test.txt", b"content")
    with pytest.raises(HTTPException) as exc:
        speech_service.upload_audio(file)
    assert exc.value.status_code == 400
    assert "Only wav/mp3/m4a are supported" in exc.value.detail


def test_upload_audio_dedup():
    file = FakeUploadFile("test.wav", b"content")
    with patch("app.services.speech_service.has_source_audio", return_value=True) as mock_has, \
         patch("app.services.speech_service.process_audio_task") as mock_task:
        res = speech_service.upload_audio(file)
        assert res["status"] == "Audio already uploaded and indexed."
        mock_has.assert_called_once_with("test.wav")
        mock_task.delay.assert_not_called()


def test_upload_audio_success():
    file = FakeUploadFile("new.wav", b"audio-data")
    with patch("app.services.speech_service.has_source_audio", return_value=False), \
         patch("app.services.speech_service.audio_duration_s", return_value=3600.0), \
         patch("app.services.speech_service.process_audio_task") as mock_task, \
         patch("app.services.speech_service.update_status") as mock_status:

        mock_task.delay.return_value = MagicMock(id="task_abc")

        res = speech_service.upload_audio(file)
        assert res["status"] == "processing"
        assert res["filename"] == "new.wav"
        mock_task.delay.assert_called_once()
        mock_status.assert_called_once_with("new.wav", "task_abc", "processing")
    with open(saved("new.wav"), "rb") as f:
        assert f.read() == b"audio-data"


def test_upload_over_the_size_limit_is_rejected_and_not_kept():
    file = FakeUploadFile("big.mp3", b"x" * 2048)
    with patch("app.services.speech_service.has_source_audio", return_value=False), \
         patch("app.services.speech_service.MAX_UPLOAD_BYTES", 1024), \
         patch("app.services.speech_service.process_audio_task") as mock_task:
        with pytest.raises(HTTPException) as exc:
            speech_service.upload_audio(file)
    assert exc.value.status_code == 413
    assert not os.path.exists(saved("big.mp3"))
    mock_task.delay.assert_not_called()


def test_upload_longer_than_the_duration_limit_is_rejected_and_not_kept():
    # a low-bitrate file can be under the size limit and still too long for the worker's RAM
    file = FakeUploadFile("long.mp3", b"audio")
    with patch("app.services.speech_service.has_source_audio", return_value=False), \
         patch("app.services.speech_service.audio_duration_s", return_value=4.6 * 3600), \
         patch("app.services.speech_service.process_audio_task") as mock_task:
        with pytest.raises(HTTPException) as exc:
            speech_service.upload_audio(file)
    assert exc.value.status_code == 413
    assert "4.5" in exc.value.detail
    assert not os.path.exists(saved("long.mp3"))
    mock_task.delay.assert_not_called()


def test_upload_that_is_not_readable_audio_is_rejected_and_not_kept():
    file = FakeUploadFile("junk.wav", b"not audio at all")
    with patch("app.services.speech_service.has_source_audio", return_value=False), \
         patch("app.services.speech_service.process_audio_task") as mock_task:
        with pytest.raises(HTTPException) as exc:
            speech_service.upload_audio(file)
    assert exc.value.status_code == 400
    assert not os.path.exists(saved("junk.wav"))
    mock_task.delay.assert_not_called()


def test_audio_duration_of_a_real_wav(tmp_path):
    p = tmp_path / "one_second.wav"
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x00" * 16000)
    assert speech_service.audio_duration_s(str(p)) == pytest.approx(1.0, abs=0.05)


def test_limits_match_the_architecture_design():
    # 600 MB per file: a 4.5 h file at 256 kbps (or 16 kHz mono wav) is ~518 MB, with room for tags; 4.5 h fits the worker's 7G
    assert speech_service.MAX_UPLOAD_BYTES == 600 * 1024 * 1024
    assert speech_service.MAX_AUDIO_SECONDS == 4.5 * 3600
