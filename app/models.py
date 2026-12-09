from pydantic import BaseModel, Field
from typing import Optional


class Citation(BaseModel):
    document_id: str
    filename: str
    page: int
    excerpt: str


class UploadResponse(BaseModel):
    document_id: str
    filename: str
    page_count: int
    chunk_count: int


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    document_ids: list[str] = Field(default_factory=list)
    question: str = Field(min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation]
    excerpts: list[Citation]


class SummarizeRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    document_ids: list[str] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    components: dict[str, str]
