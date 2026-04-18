from __future__ import annotations

from functools import lru_cache

from app.config import Settings, get_settings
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
def get_chunking_service(settings: Settings = None) -> ChunkingService:
    s = settings or get_settings()
    return ChunkingService(chunk_size=s.chunk_size, chunk_overlap=s.chunk_overlap)


@lru_cache()
def get_embedding_service(settings: Settings = None) -> EmbeddingService:
    s = settings or get_settings()
    return EmbeddingService(api_key=s.openai_api_key, model=s.openai_embedding_model)


@lru_cache()
def get_vector_store(settings: Settings = None) -> VectorStore:
    s = settings or get_settings()
    # Dimension for text-embedding-3-small = 1536
    return VectorStore(index_dir=s.faiss_index_dir, dimension=1536)


@lru_cache()
def get_rag_pipeline(settings: Settings = None) -> RAGPipeline:
    s = settings or get_settings()
    return RAGPipeline(
        embedding_service=get_embedding_service(s),
        vector_store=get_vector_store(s),
        api_key=s.openai_api_key,
        model=s.openai_model,
        top_k=s.top_k_results,
        max_tokens=s.max_response_tokens,
        temperature=s.temperature,
    )
