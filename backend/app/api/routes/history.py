from __future__ import annotations

from fastapi import APIRouter, Depends, status

from app.api.session_store import SessionStore, get_session_store
from app.models.schemas import HistoryResponse

router = APIRouter(prefix="/history", tags=["history"])


@router.get("/{session_id}", response_model=HistoryResponse)
async def get_history(
    session_id: str,
    sessions: SessionStore = Depends(get_session_store),
):
    messages = sessions.get_history(session_id)
    return HistoryResponse(session_id=session_id, messages=messages)


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def clear_history(
    session_id: str,
    sessions: SessionStore = Depends(get_session_store),
):
    sessions.clear(session_id)
