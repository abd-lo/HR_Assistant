import uuid
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.leave import LeaveBalance, LeaveRequest, LeaveStatus
from app.models.user import User
from app.schemas.leave import LeaveRequestCreate, LeaveRequestOut
from app.services.audit_service import log_audit


def _to_out(req: LeaveRequest, employee: User) -> LeaveRequestOut:
    return LeaveRequestOut(
        id=req.id,
        employee_id=req.employee_id,
        employee_name=employee.full_name,
        employee_email=employee.email,
        leave_type=req.leave_type,
        start_date=req.start_date,
        end_date=req.end_date,
        reason=req.reason,
        status=req.status,
        created_at=req.created_at,
    )


def get_employee_balances(db: Session, employee_id: uuid.UUID) -> list[LeaveBalance]:
    return list(
        db.scalars(
            select(LeaveBalance)
            .where(LeaveBalance.employee_id == employee_id)
            .order_by(LeaveBalance.leave_type)
        )
    )

def list_employee_requests(
    db: Session, employee: User
) -> list[LeaveRequestOut]:
    rows = db.scalars(
        select(LeaveRequest)
        .where(LeaveRequest.employee_id == employee.id)
        .order_by(LeaveRequest.created_at.desc())
    )
    return [_to_out(req, employee) for req in rows]


def create_leave_request(
    db: Session, *, employee: User, data: LeaveRequestCreate
) -> LeaveRequestOut:
    if data.end_date < data.start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="End date must be on or after start date",
        )

    requested_days = Decimal((data.end_date - data.start_date).days + 1)
    balance = db.scalar(
        select(LeaveBalance).where(
            LeaveBalance.employee_id == employee.id,
            LeaveBalance.leave_type == data.leave_type,
        )
    )
    if not balance or (balance.total_days - balance.used_days) < requested_days:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Insufficient {data.leave_type.value} leave balance",
        )

    req = LeaveRequest(
        employee_id=employee.id,
        leave_type=data.leave_type,
        start_date=data.start_date,
        end_date=data.end_date,
        reason=data.reason,
        status=LeaveStatus.PENDING,
    )
    db.add(req)
    db.flush()

    log_audit(
        db,
        actor=employee,
        action="LEAVE_REQUEST_SUBMITTED",
        resource_type="leave_request",
        resource_id=req.id,
        details={
            "leave_type": data.leave_type.value,
            "start_date": str(data.start_date),
            "end_date": str(data.end_date),
            "days": float(requested_days),
        },
    )
    db.commit()
    db.refresh(req)
    return _to_out(req, employee)


def list_all_leave_requests(db: Session) -> list[LeaveRequestOut]:
    rows = db.execute(
        select(LeaveRequest, User)
        .join(User, LeaveRequest.employee_id == User.id)
        .order_by(LeaveRequest.created_at.desc())
    ).all()
    return [_to_out(req, emp) for req, emp in rows]


def review_leave_request(
    db: Session,
    *,
    request_id: uuid.UUID,
    new_status: LeaveStatus,
    reviewer: User,
) -> LeaveRequestOut:
    if new_status == LeaveStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Status must be approved or rejected",
        )

    row = db.execute(
        select(LeaveRequest, User)
        .join(User, LeaveRequest.employee_id == User.id)
        .where(LeaveRequest.id == request_id)
    ).first()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Leave request not found",
        )

    req, employee = row
    if req.status != LeaveStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Leave request has already been reviewed",
        )

    if new_status == LeaveStatus.APPROVED:
        days = Decimal((req.end_date - req.start_date).days + 1)
        balance = db.scalar(
            select(LeaveBalance).where(
                LeaveBalance.employee_id == req.employee_id,
                LeaveBalance.leave_type == req.leave_type,
            )
        )
        if not balance or (balance.total_days - balance.used_days) < days:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Employee has insufficient leave balance",
            )
        balance.used_days += days

    req.status = new_status
    req.reviewed_by = reviewer.id

    log_audit(
        db,
        actor=reviewer,
        action=f"LEAVE_REQUEST_{new_status.value.upper()}",
        resource_type="leave_request",
        resource_id=req.id,
        details={"employee_id": str(req.employee_id)},
    )
    db.commit()
    db.refresh(req)
    return _to_out(req, employee)
