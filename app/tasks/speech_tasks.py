import whisper
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.celery_app import celery
from app.config import settings
from app.db.vector_store import get_vector_store
from app.db.status_db import update_status

whisper_model = whisper.load_model(settings.WHISPER_MODEL)


def transcribe(audio_path: str) -> str:
    return whisper_model.transcribe(audio_path)["text"]


def split_transcript(transcript: str, filename: str) -> list[Document]:
    """Chunks of the transcript, numbered from 0, each tagged with the audio it came from."""
    splitter = RecursiveCharacterTextSplitter(chunk_size=settings.CHUNK_SIZE, chunk_overlap=settings.CHUNK_OVERLAP)
    chunks = splitter.split_documents([Document(page_content=transcript)])
    for i, chunk in enumerate(chunks):
        chunk.metadata = {"source_audio": filename, "chunk_id": i}
    return chunks


def index_transcript(transcript: str, filename: str, collection_name: str | None = None) -> int:
    """Write the transcript's chunks into the collection; returns the chunk count (0 for silent audio)."""
    if not transcript.strip():
        return 0
    chunks = split_transcript(transcript, filename)
    get_vector_store(collection_name).add_documents(chunks)
    return len(chunks)


@celery.task
def process_audio_task(audio_path: str, filename: str, transcript_path: str):
    try:
        transcript = transcribe(audio_path)
        with open(transcript_path, "w", encoding="utf-8") as f:
            f.write(transcript)
        index_transcript(transcript, filename)
        update_status(filename, process_audio_task.request.id, "completed")
        return {"filename": filename, "status": "completed"}
    except Exception as e:
        # 失敗也更新紀錄
        update_status(filename, process_audio_task.request.id, f"failed: {str(e)}")
        raise e
