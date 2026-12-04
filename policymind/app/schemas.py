from typing import List, Optional

from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=4000)
    top_k: Optional[int] = Field(default=None, ge=1, le=50)
    score_threshold: Optional[float] = Field(default=None, ge=-1, le=1)


class Source(BaseModel):
    document_id: str
    filename: str
    page: Optional[int] = None
    chunk_id: str
    score: float
    text: str


class AskResponse(BaseModel):
    question: str
    answer: str
    found: bool
    mode: str = "extractive_retrieval"
    sources: List[Source]
    notice: str


class IngestResponse(BaseModel):
    document_id: str
    filename: str
    pages: int
    chunks: int
    status: str


class DocumentInfo(BaseModel):
    document_id: str
    filename: str
    pages: int
    chunks: int
    indexed_at: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    app: str
    embedding_model: str
    vector_store: str
    llm_enabled: bool = False
