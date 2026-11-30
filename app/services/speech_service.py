import os
from fastapi import UploadFile, HTTPException
from app.tasks.speech_tasks import process_audio_task
from app.db.status_db import update_status
from app.db.vector_store import has_source_audio
from app.config import settings

UPLOAD_AUDIO_DIR = settings.UPLOAD_AUDIO_DIR
TRANSCRIPT_DIR = settings.TRANSCRIPT_DIR
MAX_UPLOAD_BYTES = settings.MAX_UPLOAD_MB * 1024 * 1024
MAX_AUDIO_SECONDS = settings.MAX_AUDIO_HOURS * 3600
CHUNK_BYTES = 1024 * 1024

os.makedirs(UPLOAD_AUDIO_DIR, exist_ok=True)
os.makedirs(TRANSCRIPT_DIR, exist_ok=True)


def audio_duration_s(path: str) -> float:
    """The audio's length from the container header (PyAV, already installed for faster-whisper)."""
    import av

    with av.open(path) as container:
        if container.duration is not None:
            return container.duration / av.time_base
        stream = container.streams.audio[0]
        return float(stream.duration * stream.time_base)


def _reject(audio_path: str, status_code: int, detail: str):
    if os.path.exists(audio_path):
        os.remove(audio_path)
    raise HTTPException(status_code=status_code, detail=detail)


def _save_streaming(file: UploadFile, audio_path: str) -> None:
    """Copy the upload to disk 1 MB at a time, so the web container's RAM does not grow with the file."""
    written = 0
    with open(audio_path, "wb") as buffer:
        while chunk := file.file.read(CHUNK_BYTES):
            written += len(chunk)
            if written > MAX_UPLOAD_BYTES:
                break
            buffer.write(chunk)
    file.file.close()
    if written > MAX_UPLOAD_BYTES:
        _reject(audio_path, 413, f"File exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")


def upload_audio(file: UploadFile):
    if not (
        file.filename.endswith(".wav")
        or file.filename.endswith(".mp3")
        or file.filename.endswith(".m4a")
    ):
        raise HTTPException(
            status_code=400,
            detail="Only wav/mp3/m4a are supported."
        )

    filename = file.filename
    audio_path = os.path.join(UPLOAD_AUDIO_DIR, filename)

    if has_source_audio(filename):
        return {
            "filename": filename,
            "status": "Audio already uploaded and indexed."
        }

    _save_streaming(file, audio_path)

    try:
        seconds = audio_duration_s(audio_path)
    except Exception:
        _reject(audio_path, 400, "Could not read the audio file.")
    if seconds > MAX_AUDIO_SECONDS:
        _reject(audio_path, 413, f"Audio is {seconds / 3600:.2f} h; the limit is {MAX_AUDIO_SECONDS / 3600:g} h.")

    transcript_filename = (os.path.splitext(filename)[0] + ".txt")
    transcript_path = os.path.join(TRANSCRIPT_DIR, transcript_filename)

    # 觸發 Celery 任務
    task = process_audio_task.delay(audio_path, filename, transcript_path)

    # 紀錄進度為 "processing"
    update_status(filename, task.id, "processing")

    return {
        "filename": filename,
        "status": "processing"
    }
