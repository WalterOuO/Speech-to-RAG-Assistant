import os
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_BACKEND_URL: str = "redis://localhost:6379/0"
    
    UPLOAD_AUDIO_DIR: str = "./uploaded_audio"
    TRANSCRIPT_DIR: str = "./transcripts"
    DB_PATH: str = "./file_status_db/transcripts_status.db"
    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
    OLLAMA_MODEL: str = "qwen3:8b"
    OLLAMA_HOST: str = "http://localhost:11434"
    # Ollama silently truncates prompts beyond num_ctx (its default is 2048)
    OLLAMA_NUM_CTX: int = 8192
    # qwen3 thinking mode doesn't change the answer text but is much slower
    OLLAMA_REASONING: bool = False
    # Retrieval / chunking knobs, tunable from .env for evaluation sweeps
    RAG_TOP_K: int = 5
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 20
    # Step 4 retrieval strategies; the defaults keep the original behaviour
    CHUNK_STRATEGY: str = "chars"        # "chars" (RecursiveCharacterTextSplitter) or "sentences"
    CHUNK_OVERLAP_SENTENCES: int = 0     # with "sentences": sentences repeated at the start of the next chunk
    EPISODE_HEADER: bool = False         # prepend "Episode: <name from the filename>" to every chunk
    EPISODE_SUMMARY: bool = False        # with EPISODE_HEADER: also a per-episode "Summary: ..." line
    RAG_WINDOW: int = 0                  # return each hit with this many neighbouring chunks on each side
    RAG_CANDIDATES: int = 20             # hits fetched before reranking / windowing
    RERANK_MODEL: str = ""               # cross-encoder for reranking on CPU; "" = off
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