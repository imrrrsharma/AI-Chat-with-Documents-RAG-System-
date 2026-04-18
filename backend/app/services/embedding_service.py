from __future__ import annotations

import asyncio
from functools import lru_cache
from typing import List

from app.utils.logger import get_logger

logger = get_logger(__name__)


@lru_cache(maxsize=1)
def _load_model(model_name: str):
    """Load and cache the sentence-transformers model (downloads on first use ~90 MB)."""
    from sentence_transformers import SentenceTransformer
    logger.info("Loading embedding model '%s' (first run downloads ~90 MB) ...", model_name)
    model = SentenceTransformer(model_name)
    logger.info("Embedding model loaded. Dimension: %d", model.get_sentence_embedding_dimension())
    return model


class EmbeddingService:
    """
    Local embedding service using sentence-transformers.
    No API key required — model runs on CPU (or GPU if available).

    Default model: all-MiniLM-L6-v2  (384-dim, ~90 MB, fast and accurate)
    """

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self._model_name = model_name
        self._model = None  # lazy-loaded on first call

    def _get_model(self):
        if self._model is None:
            self._model = _load_model(self._model_name)
        return self._model

    async def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Embed a list of texts, returning a list of float vectors."""
        if not texts:
            return []
        model = self._get_model()
        loop = asyncio.get_event_loop()
        # Run CPU-bound encoding in thread pool so the event loop stays responsive
        vectors = await loop.run_in_executor(
            None,
            lambda: model.encode(texts, batch_size=64, show_progress_bar=False, normalize_embeddings=True),
        )
        return vectors.tolist()

    async def embed_query(self, query: str) -> List[float]:
        embeddings = await self.embed_texts([query])
        return embeddings[0]

    @property
    def dimension(self) -> int:
        return self._get_model().get_sentence_embedding_dimension()
