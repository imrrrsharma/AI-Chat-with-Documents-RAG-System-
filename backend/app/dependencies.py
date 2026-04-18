from __future__ import annotations

from functools import lru_cache

from app.config import get_settings
from app.services.chunking_service import ChunkingService
from app.services.document_loader import DocumentLoader
from app.services.embedding_service import EmbeddingService
from app.services.rag_pipeline import RAGPipeline
from app.services.vector_store import VectorStore
from app.utils.logger import get_logger

logger = get_logger(__name__)


@lru_cache()
def get_document_loader() -> DocumentLoader:
    return DocumentLoader()


@lru_cache()
def get_chunking_service() -> ChunkingService:
    s = get_settings()
    return ChunkingService(chunk_size=s.chunk_size, chunk_overlap=s.chunk_overlap)


@lru_cache()
def get_embedding_service() -> EmbeddingService:
    s = get_settings()
    return EmbeddingService(model_name=s.embedding_model)


@lru_cache()
def get_vector_store() -> VectorStore:
    s = get_settings()
    return VectorStore(index_dir=s.faiss_index_dir, dimension=s.embedding_dimension)


@lru_cache()
def get_rag_pipeline() -> RAGPipeline:
    s = get_settings()
    return RAGPipeline(
        embedding_service=get_embedding_service(),
        vector_store=get_vector_store(),
        api_key=s.anthropic_api_key,
        model=s.anthropic_model,
        top_k=s.top_k_results,
        max_tokens=s.max_response_tokens,
        temperature=s.temperature,
    )
