from unittest import result
import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from requests import session
from requests import session
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.auth import get_current_user
from app.db.database import get_db
from app.models.models import ChatMessage, ChatSession, User
from app.services.llm_service import generate_answer, stream_answer

router = APIRouter(prefix="/chat", tags=["Chat"])


class QueryRequest(BaseModel):
    question: str
    session_id: str | None = None
    stream: bool = False


@router.post("/query")
async def query(
    payload: QueryRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not payload.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    # ── Get or create session ─────────────────────────────────────────────────
    if payload.session_id:
        result = await db.execute(
            select(ChatSession).where(
                ChatSession.id == uuid.UUID(payload.session_id),
                ChatSession.user_id == current_user.id,   # ensure ownership
            )
        )
        session = result.scalar_one_or_none()
        if not session:
            raise HTTPException(status_code=404, detail="Session not found.")
    else:
        session = ChatSession(
            id=uuid.uuid4(),
            user_id=current_user.id,
            title=payload.question[:60],
        )
        db.add(session)
        await db.commit()
        await db.refresh(session)

    # ── Load recent history ───────────────────────────────────────────────────
    hist_result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at.asc())
    )
    history = [
        {"role": m.role, "content": m.content}
        for m in hist_result.scalars().all()
    ]

    # ── Streaming response ────────────────────────────────────────────────────
    if payload.stream:
        async def token_generator():
            full_answer = []
            async for token in stream_answer(payload.question, history):
                full_answer.append(token)
                yield token
            await _save_messages(db, session.id, payload.question, "".join(full_answer))

        return StreamingResponse(token_generator(), media_type="text/plain")

    # ── Standard response ─────────────────────────────────────────────────────
    result = await generate_answer(payload.question, history)

    await _save_messages(db, session.id, payload.question, result["answer"])

    return {
    "answer": result["answer"],
    "sources": result["sources"],
    "session_id": str(session.id),
    }


async def _save_messages(db, session_id, question, answer):
    db.add(ChatMessage(session_id=session_id, role="user", content=question))
    db.add(ChatMessage(session_id=session_id, role="assistant", content=answer))
    await db.commit()


@router.get("/sessions")
async def list_sessions(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.created_at.desc())
    )
    sessions = result.scalars().all()
    return [{"id": str(s.id), "title": s.title, "created_at": s.created_at.isoformat()} for s in sessions]


@router.get("/sessions/{session_id}/history")
async def get_history(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == uuid.UUID(session_id))
        .order_by(ChatMessage.created_at.asc())
    )
    return [{"role": m.role, "content": m.content, "at": m.created_at.isoformat()} for m in result.scalars().all()]
