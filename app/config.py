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
    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_COLLECTION: str = "speech_rag_collection"
    WHISPER_MODEL: str = "base"
    STREAMLIT_BACKEND_URL: str = "http://localhost:8002"  
    
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()