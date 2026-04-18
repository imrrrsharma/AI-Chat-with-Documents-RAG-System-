from __future__ import annotations

import time
from collections import defaultdict
from typing import Dict, List

from app.models.schemas import ChatMessage


class SessionStore:
    """In-memory session store. Replace with Redis for multi-worker deployments."""

    def __init__(self, ttl: int = 3600):
        self._store: Dict[str, List[ChatMessage]] = defaultdict(list)
        self._last_access: Dict[str, float] = {}
        self._ttl = ttl

    def get_history(self, session_id: str) -> List[ChatMessage]:
        self._evict_expired()
        self._last_access[session_id] = time.time()
        return list(self._store[session_id])

    def append(self, session_id: str, message: ChatMessage) -> None:
        self._store[session_id].append(message)
        self._last_access[session_id] = time.time()

    def clear(self, session_id: str) -> None:
        self._store.pop(session_id, None)
        self._last_access.pop(session_id, None)

    def _evict_expired(self) -> None:
        now = time.time()
        expired = [sid for sid, t in self._last_access.items() if now - t > self._ttl]
        for sid in expired:
            self._store.pop(sid, None)
            self._last_access.pop(sid, None)


# Module-level singleton — shared across all requests in a single worker process
_session_store: SessionStore | None = None


def get_session_store() -> SessionStore:
    global _session_store
    if _session_store is None:
        _session_store = SessionStore()
    return _session_store
