from __future__ import annotations

import json
from typing import AsyncGenerator, List, Optional, Tuple

import anthropic

from app.models.schemas import ChatMessage, DocumentChunk, MessageRole
from app.services.embedding_service import EmbeddingService
from app.services.vector_store import VectorStore
from app.utils.logger import get_logger

logger = get_logger(__name__)

_SYSTEM_PROMPT = """You are a knowledgeable assistant that answers questions strictly based on \
the provided document context.

Rules:
- Answer only from the given context. Do not use outside knowledge.
- If the context does not contain enough information to answer, say so clearly.
- Be concise yet thorough. Use markdown for clarity when appropriate.
- Always cite the source document and page number when referencing specific facts.
- If multiple sources agree, mention all of them."""

_CONTEXT_TEMPLATE = """Context from documents:
{context}

---
Question: {query}

Answer:"""


class RAGPipeline:
    def __init__(
        self,
        embedding_service: EmbeddingService,
        vector_store: VectorStore,
        api_key: str,
        model: str = "claude-sonnet-4-6",
        top_k: int = 5,
        max_tokens: int = 2048,
        temperature: float = 0.1,
    ):
        self._embedder = embedding_service
        self._store = vector_store
        self._client = anthropic.AsyncAnthropic(api_key=api_key)
        self._model = model
        self._top_k = top_k
        self._max_tokens = max_tokens
        self._temperature = temperature

    async def retrieve(
        self, query: str, document_ids: Optional[List[str]] = None
    ) -> List[Tuple[DocumentChunk, float]]:
        query_emb = await self._embedder.embed_query(query)
        results = await self._store.similarity_search(query_emb, top_k=self._top_k, document_ids=document_ids)
        return [
            (
                DocumentChunk(
                    chunk_id=chunk.chunk_id,
                    document_id=chunk.document_id,
                    filename=chunk.filename,
                    page=chunk.page,
                    text=chunk.text,
                    score=round(score, 4),
                ),
                score,
            )
            for chunk, score in results
        ]

    def _build_context(self, chunks: List[Tuple[DocumentChunk, float]]) -> str:
        parts = []
        for i, (chunk, _) in enumerate(chunks, start=1):
            parts.append(f"[{i}] Source: {chunk.filename} (page {chunk.page})\n{chunk.text}")
        return "\n\n".join(parts)

    def _build_messages(self, query: str, context: str, history: List[ChatMessage]) -> List[dict]:
        """Build Anthropic messages array (user/assistant alternating, no system role)."""
        messages = []
        for msg in history[-12:]:
            if msg.role in (MessageRole.user, MessageRole.assistant):
                messages.append({"role": msg.role.value, "content": msg.content})

        user_content = _CONTEXT_TEMPLATE.format(context=context, query=query)
        messages.append({"role": "user", "content": user_content})
        return messages

    async def stream_answer(
        self,
        query: str,
        history: List[ChatMessage],
        document_ids: Optional[List[str]] = None,
    ) -> AsyncGenerator[str, None]:
        """
        Yields Server-Sent Event strings:
          data: {"type":"sources","data":[...]}
          data: {"type":"token","data":"..."}
          data: {"type":"done"}
        """
        chunks = await self.retrieve(query, document_ids)
        if not chunks:
            yield _sse("error", {"message": "No relevant documents found. Please upload documents first."})
            return

        sources = [c.model_dump() for c, _ in chunks]
        yield _sse("sources", sources)

        context = self._build_context(chunks)
        messages = self._build_messages(query, context, history)

        logger.info("Streaming answer via %s (top-%d chunks)", self._model, len(chunks))

        async with self._client.messages.stream(
            model=self._model,
            system=_SYSTEM_PROMPT,
            messages=messages,
            max_tokens=self._max_tokens,
            temperature=self._temperature,
        ) as stream:
            async for text in stream.text_stream:
                yield _sse("token", {"data": text})

        yield _sse("done", {})


def _sse(event_type: str, payload) -> str:
    return f"data: {json.dumps({'type': event_type, 'data': payload})}\n\n"
