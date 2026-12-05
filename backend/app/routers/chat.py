import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.rate_limit import add_tokens_to_daily_budget, check_chat_rate_limit
from app.core.security import require_employee
from app.db.database import get_db
from app.db.redis import get_redis
from app.models.chat import ChatMessage, ChatSession
from app.models.user import User
from app.schemas.chat import (
    ChatMessageOut,
    ChatSendRequest,
    ChatSendResponse,
    ChatSessionOut,
)
from app.services.agent_service import run_agent_turn

router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("/sessions", response_model=list[ChatSessionOut])
def list_my_sessions(
    db: Session = Depends(get_db),
    employee: User = Depends(require_employee),
) -> list[ChatSessionOut]:
    sessions = db.scalars(
        select(ChatSession)
        .where(ChatSession.employee_id == employee.id)
        .order_by(ChatSession.updated_at.desc())
    )
    return [ChatSessionOut.model_validate(s) for s in sessions]


@router.post(
    "/sessions",
    response_model=ChatSessionOut,
    status_code=status.HTTP_201_CREATED,
)
def create_session(
    db: Session = Depends(get_db),
    employee: User = Depends(require_employee),
) -> ChatSessionOut:
    session = ChatSession(employee_id=employee.id, title="New Chat")
    db.add(session)
    db.commit()
    db.refresh(session)
    return ChatSessionOut.model_validate(session)


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessageOut])
def get_my_session_messages(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
    employee: User = Depends(require_employee),
) -> list[ChatMessageOut]:
    session = db.scalar(
        select(ChatSession).where(
            ChatSession.id == session_id,
            ChatSession.employee_id == employee.id,
        )
    )
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found",
        )
    messages = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at.asc())
    )
    return [ChatMessageOut.model_validate(m) for m in messages]


@router.post(
    "/messages",
    response_model=ChatSendResponse,
    dependencies=[Depends(check_chat_rate_limit)],
)
async def send_message(
    body: ChatSendRequest,
    db: Session = Depends(get_db),
    r: Redis = Depends(get_redis),
    employee: User = Depends(require_employee),
) -> ChatSendResponse:
    if body.session_id is not None:
        session = db.scalar(
            select(ChatSession).where(
                ChatSession.id == body.session_id,
                ChatSession.employee_id == employee.id,
            )
        )
        if not session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat session not found",
            )
    else:
        title = body.message.strip()[:50] or "New Chat"
        session = ChatSession(employee_id=employee.id, title=title)
        db.add(session)
        db.flush()

    assistant_msg, leave_draft, tokens_used, model_used = await run_agent_turn(
        db=db,
        employee=employee,
        session=session,
        user_message=body.message,
    )
    await add_tokens_to_daily_budget(r, employee.id, tokens_used)

    return ChatSendResponse(
        session=ChatSessionOut.model_validate(session),
        assistant_message=ChatMessageOut.model_validate(assistant_msg),
        leave_draft=leave_draft,
        model_used=model_used,
    )
