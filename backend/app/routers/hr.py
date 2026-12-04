import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import require_hr
from app.db.database import get_db
from app.models.chat import ChatMessage, ChatSession
from app.models.user import User, UserRole
from app.schemas.auth import UserOut
from app.schemas.chat import ChatMessageOut, ChatSessionOut
from app.schemas.leave import LeaveRequestOut, LeaveRequestReview
from app.schemas.policy import (
    PolicyCreateRequest,
    PolicyOut,
    PolicyUpdateRequest,
)
from app.services.leave_service import (
    list_all_leave_requests,
    review_leave_request,
)
from app.services.policy_service import (
    create_policy,
    delete_policy,
    list_policies,
    update_policy,
)

router = APIRouter(prefix="/hr", tags=["hr"])


# --- Leave Request Inbox ---


@router.get("/leave-requests", response_model=list[LeaveRequestOut])
def hr_leave_inbox(
    db: Session = Depends(get_db),
    _: User = Depends(require_hr),
) -> list[LeaveRequestOut]:
    return list_all_leave_requests(db)


@router.patch("/leave-requests/{request_id}", response_model=LeaveRequestOut)
def hr_review_leave(
    request_id: uuid.UUID,
    body: LeaveRequestReview,
    db: Session = Depends(get_db),
    hr_user: User = Depends(require_hr),
) -> LeaveRequestOut:
    return review_leave_request(
        db,
        request_id=request_id,
        new_status=body.status,
        reviewer=hr_user,
    )


# --- Employee Session Browser ---


@router.get("/employees", response_model=list[UserOut])
def list_employees(
    db: Session = Depends(get_db),
    _: User = Depends(require_hr),
) -> list[UserOut]:
    employees = db.scalars(
        select(User)
        .where(User.role == UserRole.EMPLOYEE, User.is_active.is_(True))
        .order_by(User.full_name)
    )
    return [UserOut.model_validate(e) for e in employees]


@router.get(
    "/employees/{employee_id}/sessions", response_model=list[ChatSessionOut]
)
def list_employee_sessions(
    employee_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_hr),
) -> list[ChatSessionOut]:
    employee = db.scalar(
        select(User).where(
            User.id == employee_id,
            User.role == UserRole.EMPLOYEE,
            User.is_active.is_(True),
        )
    )
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found",
        )
    sessions = db.scalars(
        select(ChatSession)
        .where(ChatSession.employee_id == employee_id)
        .order_by(ChatSession.updated_at.desc())
    )
    return [ChatSessionOut.model_validate(s) for s in sessions]


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessageOut])
def get_session_transcript(
    session_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_hr),
) -> list[ChatMessageOut]:
    session = db.get(ChatSession, session_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found",
        )
    messages = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.asc())
    )
    return [ChatMessageOut.model_validate(m) for m in messages]


# --- Policy Document Management ---


@router.get("/policies", response_model=list[PolicyOut])
def hr_list_policies(
    db: Session = Depends(get_db),
    _: User = Depends(require_hr),
) -> list[PolicyOut]:
    return [PolicyOut.model_validate(p) for p in list_policies(db)]


@router.post(
    "/policies",
    response_model=PolicyOut,
    status_code=status.HTTP_201_CREATED,
)
async def hr_create_policy(
    body: PolicyCreateRequest,
    db: Session = Depends(get_db),
    hr_user: User = Depends(require_hr),
) -> PolicyOut:
    doc = await create_policy(
        db, title=body.title, content=body.content, hr_user=hr_user
    )
    return PolicyOut.model_validate(doc)


@router.put("/policies/{policy_id}", response_model=PolicyOut)
async def hr_update_policy(
    policy_id: uuid.UUID,
    body: PolicyUpdateRequest,
    db: Session = Depends(get_db),
    hr_user: User = Depends(require_hr),
) -> PolicyOut:
    doc = await update_policy(
        db,
        policy_id=policy_id,
        title=body.title,
        content=body.content,
        hr_user=hr_user,
    )
    return PolicyOut.model_validate(doc)


@router.delete("/policies/{policy_id}", status_code=status.HTTP_204_NO_CONTENT)
def hr_delete_policy(
    policy_id: uuid.UUID,
    db: Session = Depends(get_db),
    hr_user: User = Depends(require_hr),
) -> None:
    delete_policy(db, policy_id=policy_id, hr_user=hr_user)
