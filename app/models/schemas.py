from pydantic import BaseModel


class AudioUploadResponse(BaseModel):
    filename: str
    status: str

class AudioStatusResponse(BaseModel):
    filename: str
    status: str

class QueryRequest(BaseModel):
    question: str
    
class Source(BaseModel):
    filename: str
    chunk: int                       # the hit's chunk id
    window: list[int] | None = None  # [first, last] chunk ids of the window sent to the LLM
    text: str = ""                   # the passage exactly as it went into the prompt

class QueryResponse(BaseModel):
    question: str
    answer: str
    sources: list[Source]
