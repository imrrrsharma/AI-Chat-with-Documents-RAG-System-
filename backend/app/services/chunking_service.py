from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List
from uuid import uuid4

import tiktoken

from app.services.document_loader import LoadedDocument, RawPage
from app.utils.logger import get_logger

logger = get_logger(__name__)

# Separators tried in order — mirrors LangChain's RecursiveCharacterTextSplitter
_SEPARATORS = ["\n\n", "\n", ". ", " ", ""]


@dataclass
class TextChunk:
    chunk_id: str = field(default_factory=lambda: str(uuid4()))
    document_id: str = ""
    filename: str = ""
    page: int = 0
    text: str = ""
    token_count: int = 0


class ChunkingService:
    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 150, model: str = "cl100k_base"):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self._enc = tiktoken.get_encoding(model)

    # ── Public ────────────────────────────────────────────────────────────────

    def chunk_document(self, doc: LoadedDocument) -> List[TextChunk]:
        chunks: List[TextChunk] = []
        for page in doc.pages:
            chunks.extend(self._chunk_page(page))
        logger.info("Chunked '%s' into %d chunks", doc.filename, len(chunks))
        return chunks

    # ── Private ───────────────────────────────────────────────────────────────

    def _token_count(self, text: str) -> int:
        return len(self._enc.encode(text))

    def _split_text(self, text: str, separators: List[str]) -> List[str]:
        """Recursively split text using the first separator that produces manageable pieces."""
        if not separators:
            return [text]

        sep = separators[0]
        remaining = separators[1:]

        if sep == "":
            parts = list(text)
        else:
            parts = re.split(re.escape(sep), text)

        good: List[str] = []
        too_long: List[str] = []

        for part in parts:
            part = part.strip()
            if not part:
                continue
            if self._token_count(part) <= self.chunk_size:
                good.append(part)
            else:
                too_long.extend(self._split_text(part, remaining))

        return good + too_long

    def _merge_splits(self, splits: List[str]) -> List[str]:
        """Merge small splits into chunks respecting chunk_size, with overlap."""
        chunks: List[str] = []
        current_tokens: List[str] = []
        current_len = 0

        for split in splits:
            split_len = self._token_count(split)

            if current_len + split_len > self.chunk_size and current_tokens:
                chunks.append(" ".join(current_tokens))
                # Retain overlap: drop tokens from the front until we're under chunk_overlap
                while current_tokens and current_len > self.chunk_overlap:
                    removed = current_tokens.pop(0)
                    current_len -= self._token_count(removed)

            current_tokens.append(split)
            current_len += split_len

        if current_tokens:
            chunks.append(" ".join(current_tokens))

        return chunks

    def _chunk_page(self, page: RawPage) -> List[TextChunk]:
        if self._token_count(page.text) <= self.chunk_size:
            return [
                TextChunk(
                    document_id=page.document_id,
                    filename=page.filename,
                    page=page.page_number,
                    text=page.text,
                    token_count=self._token_count(page.text),
                )
            ]

        splits = self._split_text(page.text, _SEPARATORS)
        merged = self._merge_splits(splits)
        return [
            TextChunk(
                document_id=page.document_id,
                filename=page.filename,
                page=page.page_number,
                text=chunk,
                token_count=self._token_count(chunk),
            )
            for chunk in merged
            if chunk.strip()
        ]
