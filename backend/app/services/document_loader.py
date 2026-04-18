from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

import pypdf

from app.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class RawPage:
    page_number: int      # 1-indexed
    text: str
    document_id: str
    filename: str


@dataclass
class LoadedDocument:
    document_id: str
    filename: str
    pages: List[RawPage] = field(default_factory=list)

    @property
    def full_text(self) -> str:
        return "\n\n".join(p.text for p in self.pages)


class DocumentLoader:
    """Loads and extracts text from PDF files."""

    def load_from_bytes(self, data: bytes, filename: str, document_id: str) -> LoadedDocument:
        logger.info("Loading PDF '%s' (doc_id=%s)", filename, document_id)
        reader = pypdf.PdfReader(io.BytesIO(data))
        pages: List[RawPage] = []

        for i, pdf_page in enumerate(reader.pages, start=1):
            text = pdf_page.extract_text() or ""
            text = text.strip()
            if not text:
                logger.debug("Page %d of '%s' yielded no text — skipping", i, filename)
                continue
            pages.append(RawPage(page_number=i, text=text, document_id=document_id, filename=filename))

        logger.info("Loaded %d pages from '%s'", len(pages), filename)
        return LoadedDocument(document_id=document_id, filename=filename, pages=pages)

    def load_from_path(self, path: Path, document_id: str) -> LoadedDocument:
        data = path.read_bytes()
        return self.load_from_bytes(data, path.name, document_id)
