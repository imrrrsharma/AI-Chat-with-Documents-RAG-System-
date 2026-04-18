from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


# ── Shared ────────────────────────────────────────────────────────────────────

class DocumentChunk(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    page: int
    text: str
    score: Optional[float] = None


# ── Upload ────────────────────────────────────────────────────────────────────

class UploadResponse(BaseModel):
    document_id: str
    filename: str
    num_chunks: int
    message: str


# ── Chat / Query ──────────────────────────────────────────────────────────────

class QueryRequest(BaseModel):
    session_id: str = Field(default_factory=lambda: str(uuid4()))
    query: str = Field(..., min_length=1, max_length=4096)
    document_ids: Optional[List[str]] = None  # None = search all documents


class MessageRole(str, Enum):
    user = "user"
    assistant = "assistant"
    system = "system"


class ChatMessage(BaseModel):
    role: MessageRole
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    sources: Optional[List[DocumentChunk]] = None


# ── History ───────────────────────────────────────────────────────────────────

class HistoryResponse(BaseModel):
    session_id: str
    messages: List[ChatMessage]


# ── Error ─────────────────────────────────────────────────────────────────────

class ErrorResponse(BaseModel):
    detail: str
    error_code: Optional[str] = None
