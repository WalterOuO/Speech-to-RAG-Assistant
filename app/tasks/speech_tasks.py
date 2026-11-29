"""Upload processing: ASR transcription, chunking, and indexing.

The web service imports this module too and has no GPU, so nothing heavy happens at import time:
the ASR model is built on the first transcription, the vector store on the first write.
"""
from functools import lru_cache

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.celery_app import celery
from app.config import settings
from app.db.vector_store import get_llm, get_vector_store
from app.services.chunking import build_header, sentence_chunks
from app.services.summary import summarize_episode
from app.db.status_db import update_status


@lru_cache(maxsize=1)
def get_asr_pipeline():
    from faster_whisper import BatchedInferencePipeline, WhisperModel

    model = WhisperModel(settings.ASR_MODEL, device=settings.ASR_DEVICE, compute_type=settings.ASR_COMPUTE_TYPE)
    return BatchedInferencePipeline(model=model)


def transcribe(audio_path: str, initial_prompt: str | None = None, hotwords: str | None = None) -> str:
    """The audio's text; "" when it contains no speech. prompt/hotwords are passed only when given."""
    opts = {k: v for k, v in (("initial_prompt", initial_prompt), ("hotwords", hotwords)) if v is not None}
    segments, _info = get_asr_pipeline().transcribe(
        audio_path, batch_size=settings.ASR_BATCH_SIZE, language=settings.ASR_LANGUAGE, **opts)
    return " ".join(s.text.strip() for s in segments).strip()


def split_transcript(transcript: str, filename: str, summary: str | None = None) -> list[Document]:
    """Chunks of the transcript, numbered from 0, each tagged with the audio it came from.

    With EPISODE_HEADER the episode header is prepended to every chunk and the metadata also keeps the
    header and the chunk text without it ("body"), which neighbour windows are stitched from."""
    if settings.CHUNK_STRATEGY == "sentences":
        bodies = sentence_chunks(transcript, settings.CHUNK_SIZE, settings.CHUNK_OVERLAP_SENTENCES)
    else:
        splitter = RecursiveCharacterTextSplitter(chunk_size=settings.CHUNK_SIZE,
                                                  chunk_overlap=settings.CHUNK_OVERLAP)
        bodies = [d.page_content for d in splitter.split_documents([Document(page_content=transcript)])]
    header = build_header(filename, summary if settings.EPISODE_SUMMARY else None) if settings.EPISODE_HEADER else ""
    docs = []
    for i, body in enumerate(bodies):
        meta = {"source_audio": filename, "chunk_id": i}
        if header:
            meta |= {"header": header, "body": body}
        docs.append(Document(page_content=header + body, metadata=meta))
    return docs


def index_transcript(transcript: str, filename: str, collection_name: str | None = None,
                     summary: str | None = None) -> int:
    """Write the transcript's chunks into the collection; returns the chunk count (0 for silent audio).

    With EPISODE_HEADER and EPISODE_SUMMARY on, a missing `summary` is written by the LLM first."""
    if not transcript.strip():
        return 0
    if settings.EPISODE_HEADER and settings.EPISODE_SUMMARY and summary is None:
        llm = get_llm()
        summary = summarize_episode(transcript, lambda prompt: str(llm.invoke(prompt)))
    chunks = split_transcript(transcript, filename, summary)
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
