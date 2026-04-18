from __future__ import annotations

import json
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse

from app.api.session_store import SessionStore, get_session_store
from app.dependencies import get_rag_pipeline
from app.models.schemas import ChatMessage, DocumentChunk, MessageRole, QueryRequest
from app.services.rag_pipeline import RAGPipeline
from app.utils.logger import get_logger

router = APIRouter(prefix="/query", tags=["chat"])
logger = get_logger(__name__)


@router.post("", status_code=status.HTTP_200_OK)
async def query(
    request: QueryRequest,
    pipeline: RAGPipeline = Depends(get_rag_pipeline),
    sessions: SessionStore = Depends(get_session_store),
):
    """
    Stream an answer for the given query.

    Response is an SSE stream with three event types:
      - {"type": "sources", "data": [...]}   — emitted first, before tokens
      - {"type": "token",   "data": "..."}   — one per LLM token
      - {"type": "done",    "data": {}}      — signals end-of-stream
    """
    history = sessions.get_history(request.session_id)

    # Eagerly append the user message
    user_msg = ChatMessage(role=MessageRole.user, content=request.query)
    sessions.append(request.session_id, user_msg)

    async def _generate():
        answer_tokens: List[str] = []
        sources_seen: Optional[List[DocumentChunk]] = None

        try:
            async for sse_line in pipeline.stream_answer(
                query=request.query,
                history=history,
                document_ids=request.document_ids,
            ):
                yield sse_line

                # Parse our own SSE to reconstruct the full answer for history
                if sse_line.startswith("data: "):
                    try:
                        payload = json.loads(sse_line[6:])
                        if payload["type"] == "token":
                            answer_tokens.append(payload["data"]["data"])
                        elif payload["type"] == "sources":
                            sources_seen = [DocumentChunk(**c) for c in payload["data"]]
                    except (json.JSONDecodeError, KeyError):
                        pass

        except Exception as exc:
            logger.exception("Error during RAG stream for session=%s", request.session_id)
            error_event = f"data: {json.dumps({'type': 'error', 'data': {'message': str(exc)}})}\n\n"
            yield error_event
        finally:
            # Persist assistant message to history once streaming is complete
            full_answer = "".join(answer_tokens)
            if full_answer:
                assistant_msg = ChatMessage(
                    role=MessageRole.assistant,
                    content=full_answer,
                    sources=sources_seen,
                )
                sessions.append(request.session_id, assistant_msg)

    return StreamingResponse(
        _generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # Disable Nginx buffering
        },
    )
