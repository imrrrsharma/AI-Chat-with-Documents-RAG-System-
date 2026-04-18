from __future__ import annotations

import asyncio
import json
import pickle
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import faiss
import numpy as np

from app.services.chunking_service import TextChunk
from app.utils.logger import get_logger

logger = get_logger(__name__)

_INDEX_FILE = "index.faiss"
_META_FILE = "metadata.pkl"


class VectorStore:
    """
    FAISS-backed vector store with document-level metadata.

    Thread-safety: FAISS is not thread-safe for concurrent writes.
    All mutations should be called from the same async event loop; reads are safe
    once the index is built.  For production multi-worker deployments, back this
    with a shared store (e.g. Qdrant, Pinecone, pgvector).
    """

    def __init__(self, index_dir: Path, dimension: int = 1536):
        self._index_dir = index_dir
        self._index_dir.mkdir(parents=True, exist_ok=True)
        self._dimension = dimension
        self._index: Optional[faiss.IndexFlatIP] = None   # Inner-product (cosine after normalise)
        self._chunks: List[TextChunk] = []                 # Parallel list to FAISS vectors
        self._doc_chunk_map: Dict[str, List[int]] = {}    # document_id → faiss indices
        self._load_or_create()

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def _load_or_create(self) -> None:
        index_path = self._index_dir / _INDEX_FILE
        meta_path = self._index_dir / _META_FILE

        if index_path.exists() and meta_path.exists():
            logger.info("Loading existing FAISS index from %s", self._index_dir)
            self._index = faiss.read_index(str(index_path))
            with open(meta_path, "rb") as f:
                state = pickle.load(f)
            self._chunks = state["chunks"]
            self._doc_chunk_map = state["doc_chunk_map"]
            logger.info("Loaded %d vectors for %d documents", self._index.ntotal, len(self._doc_chunk_map))
        else:
            logger.info("Creating new FAISS IndexFlatIP (dim=%d)", self._dimension)
            self._index = faiss.IndexFlatIP(self._dimension)

    def save(self) -> None:
        faiss.write_index(self._index, str(self._index_dir / _INDEX_FILE))
        with open(self._index_dir / _META_FILE, "wb") as f:
            pickle.dump({"chunks": self._chunks, "doc_chunk_map": self._doc_chunk_map}, f)
        logger.info("Saved FAISS index (%d vectors)", self._index.ntotal)

    # ── Write ─────────────────────────────────────────────────────────────────

    async def add_chunks(self, chunks: List[TextChunk], embeddings: List[List[float]]) -> None:
        if len(chunks) != len(embeddings):
            raise ValueError("chunks and embeddings must have the same length")

        vectors = np.array(embeddings, dtype="float32")
        faiss.normalize_L2(vectors)  # cosine similarity via inner product

        start_idx = len(self._chunks)
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self._index.add, vectors)

        for i, chunk in enumerate(chunks):
            global_idx = start_idx + i
            self._chunks.append(chunk)
            self._doc_chunk_map.setdefault(chunk.document_id, []).append(global_idx)

        await loop.run_in_executor(None, self.save)
        logger.info("Added %d chunks for document '%s'", len(chunks), chunks[0].document_id if chunks else "?")

    # ── Read ──────────────────────────────────────────────────────────────────

    async def similarity_search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        document_ids: Optional[List[str]] = None,
    ) -> List[Tuple[TextChunk, float]]:
        if self._index.ntotal == 0:
            return []

        vector = np.array([query_embedding], dtype="float32")
        faiss.normalize_L2(vector)

        # Over-fetch when filtering so we still get top_k after filtering
        fetch_k = top_k if document_ids is None else min(self._index.ntotal, top_k * 10)

        loop = asyncio.get_event_loop()
        scores, indices = await loop.run_in_executor(None, self._index.search, vector, fetch_k)

        results: List[Tuple[TextChunk, float]] = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0:
                continue
            chunk = self._chunks[idx]
            if document_ids and chunk.document_id not in document_ids:
                continue
            results.append((chunk, float(score)))
            if len(results) >= top_k:
                break

        return results

    def document_exists(self, document_id: str) -> bool:
        return document_id in self._doc_chunk_map

    def list_documents(self) -> List[str]:
        return list(self._doc_chunk_map.keys())
