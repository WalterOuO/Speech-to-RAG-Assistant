import os
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_BACKEND_URL: str = "redis://localhost:6379/0"
    
    UPLOAD_AUDIO_DIR: str = "./uploaded_audio"
    TRANSCRIPT_DIR: str = "./transcripts"
    # Upload limits from the system-architecture design: worker RAM peaks at ~0.2 GB + 1.06 GB per hour
    # of audio, so 4.5 h (longest episode 4.29 h) fits the worker's 7G. Size alone cannot bound the
    # duration (a 600 MB 128 kbps mp3 is ~10 h), so both are checked. 600 MB covers a 4.5 h file at 256 kbps or as
    # 16 kHz mono wav (~518 MB) with room for tags. Streamlit's cap is .streamlit/config.toml.
    MAX_UPLOAD_MB: int = 600
    MAX_AUDIO_HOURS: float = 4.5
    DB_PATH: str = "./file_status_db/transcripts_status.db"
    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
    OLLAMA_MODEL: str = "qwen3:8b"
    OLLAMA_HOST: str = "http://localhost:11434"
    # Ollama silently truncates prompts beyond num_ctx (its default is 2048)
    OLLAMA_NUM_CTX: int = 8192
    # qwen3 thinking mode doesn't change the answer text but is much slower
    OLLAMA_REASONING: bool = False
    # Retrieval / chunking knobs, tunable from .env for evaluation sweeps
    # Retrieval defaults = retrieval_opt (step 4 variant V4); the pre-step-4 values are
    # eval/acqpod/retrieval/variants.py BASELINE. Changing chunking needs re-uploaded / re-indexed audio.
    RAG_TOP_K: int = 5
    CHUNK_SIZE: int = 400                # max characters per chunk
    CHUNK_OVERLAP: int = 20              # with "chars" only
    CHUNK_STRATEGY: str = "sentences"    # "sentences" or "chars" (RecursiveCharacterTextSplitter)
    CHUNK_OVERLAP_SENTENCES: int = 0     # with "sentences": sentences repeated at the start of the next chunk
    EPISODE_HEADER: bool = True          # prepend "Episode: <name from the filename>" to every chunk
    EPISODE_SUMMARY: bool = True         # with EPISODE_HEADER: also a per-episode "Summary: ..." line (LLM at upload)
    RAG_WINDOW: int = 1                  # return each hit with this many neighbouring chunks on each side
    RAG_CANDIDATES: int = 20             # hits fetched before reranking / windowing
    RERANK_MODEL: str = "BAAI/bge-reranker-base"  # cross-encoder for reranking on CPU; "" = off
    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_COLLECTION: str = "speech_rag_collection"
    # faster-whisper ASR (worker needs a CUDA GPU with the defaults)
    ASR_MODEL: str = "large-v3-turbo"
    ASR_DEVICE: str = "cuda"
    ASR_COMPUTE_TYPE: str = "float16"
    ASR_BATCH_SIZE: int = 16
    ASR_LANGUAGE: str = "en"
    STREAMLIT_BACKEND_URL: str = "http://localhost:8002"  
    
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()