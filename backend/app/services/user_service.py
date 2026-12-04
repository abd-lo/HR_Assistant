import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.leave import LeaveBalance, LeaveType
from app.models.user import User, UserRole
from app.schemas.admin import CreateUserRequest
from app.services.audit_service import log_audit

DEFAULT_LEAVE_TOTALS: dict[LeaveType, Decimal] = {
    LeaveType.ANNUAL: Decimal("20.0"),
    LeaveType.SICK: Decimal("10.0"),
    LeaveType.UNPAID: Decimal("15.0"),
}


def list_active_users(db: Session) -> list[User]:
    return list(
        db.scalars(
            select(User)
            .where(User.is_active.is_(True))
            .order_by(User.created_at.desc())
        )
    )


def create_user(db: Session, *, data: CreateUserRequest, actor: User) -> User:
    if data.role == UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admin can only create HR or Employee accounts",
        )

    email = data.email.strip().lower()
    existing = db.scalar(
        select(User).where(User.email == email, User.is_active.is_(True))
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active user with this email already exists",
        )

    user = User(
        email=email,
        full_name=data.full_name.strip(),
        hashed_password=hash_password(data.password),
        role=data.role,
        is_active=True,
    )
    db.add(user)
    db.flush()

    if user.role == UserRole.EMPLOYEE:
        for leave_type, total_days in DEFAULT_LEAVE_TOTALS.items():
            db.add(
                LeaveBalance(
                    employee_id=user.id,
                    leave_type=leave_type,
                    total_days=total_days,
                )
            )

    log_audit(
        db,
        actor=actor,
        action="USER_CREATED",
        resource_type="user",
        resource_id=user.id,
        details={"email": user.email, "role": user.role.value},
    )
    db.commit()
    db.refresh(user)
    return user


def soft_delete_user(db: Session, *, user_id: uuid.UUID, actor: User) -> None:
    user = db.scalar(
        select(User).where(User.id == user_id, User.is_active.is_(True))
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    if user.role == UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admin accounts cannot be removed",
        )

    user.is_active = False
    user.deleted_date = datetime.now(timezone.utc)

    log_audit(
        db,
        actor=actor,
        action="USER_DELETED",
        resource_type="user",
        resource_id=user.id,
        details={"email": user.email, "role": user.role.value},
    )
    db.commit()
