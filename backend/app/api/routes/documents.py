from __future__ import annotations

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status

from app.config import Settings, get_settings
from app.dependencies import (
    get_chunking_service,
    get_document_loader,
    get_embedding_service,
    get_vector_store,
)
from app.models.schemas import UploadResponse
from app.services.chunking_service import ChunkingService
from app.services.document_loader import DocumentLoader
from app.services.embedding_service import EmbeddingService
from app.services.vector_store import VectorStore
from app.utils.logger import get_logger

router = APIRouter(prefix="/upload", tags=["documents"])
logger = get_logger(__name__)

_ALLOWED_MIME = {"application/pdf"}
_MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB


@router.post("", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile,
    settings: Settings = Depends(get_settings),
    loader: DocumentLoader = Depends(get_document_loader),
    chunker: ChunkingService = Depends(get_chunking_service),
    embedder: EmbeddingService = Depends(get_embedding_service),
    store: VectorStore = Depends(get_vector_store),
):
    if file.content_type not in _ALLOWED_MIME:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Only PDF files are accepted. Got: {file.content_type}",
        )

    data = await file.read()
    if len(data) > _MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the 50 MB limit.",
        )

    document_id = str(uuid.uuid4())
    logger.info("Processing upload: filename=%s doc_id=%s size=%d bytes", file.filename, document_id, len(data))

    try:
        doc = loader.load_from_bytes(data, file.filename, document_id)
    except Exception as exc:
        logger.exception("Failed to parse PDF '%s'", file.filename)
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"PDF parsing failed: {exc}")

    if not doc.pages:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No extractable text found in the PDF. The file may be scanned/image-only.",
        )

    chunks = chunker.chunk_document(doc)
    if not chunks:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Document produced no chunks after processing.",
        )

    texts = [c.text for c in chunks]
    embeddings = await embedder.embed_texts(texts)
    await store.add_chunks(chunks, embeddings)

    return UploadResponse(
        document_id=document_id,
        filename=file.filename,
        num_chunks=len(chunks),
        message=f"Successfully processed '{file.filename}' into {len(chunks)} searchable chunks.",
    )


@router.get("/documents", response_model=List[str], tags=["documents"])
async def list_documents(store: VectorStore = Depends(get_vector_store)):
    return store.list_documents()
