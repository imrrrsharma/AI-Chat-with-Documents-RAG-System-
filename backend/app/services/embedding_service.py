from __future__ import annotations

import asyncio
from typing import List

import openai

from app.utils.logger import get_logger

logger = get_logger(__name__)

_BATCH_SIZE = 512  # OpenAI max per request


class EmbeddingService:
    def __init__(self, api_key: str, model: str = "text-embedding-3-small"):
        self._client = openai.AsyncOpenAI(api_key=api_key)
        self._model = model

    async def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Embed a list of texts, batching as necessary."""
        if not texts:
            return []

        all_embeddings: List[List[float]] = []

        for i in range(0, len(texts), _BATCH_SIZE):
            batch = texts[i : i + _BATCH_SIZE]
            logger.debug("Embedding batch %d–%d / %d", i, i + len(batch), len(texts))
            response = await self._client.embeddings.create(model=self._model, input=batch)
            # Results are returned in the same order as input
            all_embeddings.extend([item.embedding for item in response.data])

        return all_embeddings

    async def embed_query(self, query: str) -> List[float]:
        embeddings = await self.embed_texts([query])
        return embeddings[0]
