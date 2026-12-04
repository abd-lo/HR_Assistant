import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import require_admin
from app.db.database import get_db
from app.models.audit import AuditLog, TokenUsage
from app.models.user import User
from app.schemas.admin import (
    AdminUserOut,
    AuditLogOut,
    CreateUserRequest,
    TokenUsageDashboardOut,
    UserTokenSummary,
)
from app.services.user_service import (
    create_user,
    list_active_users,
    soft_delete_user,
)

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users", response_model=list[AdminUserOut])
def get_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> list[AdminUserOut]:
    return [AdminUserOut.model_validate(u) for u in list_active_users(db)]


@router.post(
    "/users", response_model=AdminUserOut, status_code=status.HTTP_201_CREATED
)
def add_user(
    body: CreateUserRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> AdminUserOut:
    user = create_user(db, data=body, actor=admin)
    return AdminUserOut.model_validate(user)


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_user(
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> None:
    soft_delete_user(db, user_id=user_id, actor=admin)


@router.get("/usage", response_model=TokenUsageDashboardOut)
def get_token_usage(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> TokenUsageDashboardOut:
    rows = db.execute(
        select(
            User.id,
            User.email,
            User.full_name,
            User.role,
            User.is_active,
            func.coalesce(func.sum(TokenUsage.input_tokens), 0).label("input_tokens"),
            func.coalesce(func.sum(TokenUsage.output_tokens), 0).label("output_tokens"),
            func.coalesce(func.sum(TokenUsage.total_tokens), 0).label("total_tokens"),
            func.count(TokenUsage.id).label("call_count"),
        )
        .join(TokenUsage, TokenUsage.user_id == User.id)
        .group_by(User.id)
        .order_by(func.sum(TokenUsage.total_tokens).desc())
    ).all()

    users = [
        UserTokenSummary(
            user_id=row.id,
            email=row.email,
            full_name=row.full_name,
            role=row.role,
            is_active=row.is_active,
            input_tokens=int(row.input_tokens),
            output_tokens=int(row.output_tokens),
            total_tokens=int(row.total_tokens),
            call_count=int(row.call_count),
        )
        for row in rows
    ]
    grand_total = sum(u.total_tokens for u in users)
    return TokenUsageDashboardOut(total_tokens=grand_total, users=users)


@router.get("/audit-logs", response_model=list[AuditLogOut])
def get_audit_logs(
    limit: int = 100,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> list[AuditLogOut]:
    logs = db.scalars(
        select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    )
    return [AuditLogOut.model_validate(log) for log in logs]
