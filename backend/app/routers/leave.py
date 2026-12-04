from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.security import require_employee
from app.db.database import get_db
from app.models.user import User
from app.schemas.leave import (
    LeaveBalanceOut,
    LeaveRequestCreate,
    LeaveRequestOut,
)
from app.services.leave_service import (
    create_leave_request,
    get_employee_balances,
    list_employee_requests,
)

router = APIRouter(tags=["leave"])


@router.get("/leave-balances", response_model=list[LeaveBalanceOut])
def my_leave_balances(
    db: Session = Depends(get_db),
    employee: User = Depends(require_employee),
) -> list[LeaveBalanceOut]:
    balances = get_employee_balances(db, employee.id)
    return [LeaveBalanceOut.model_validate(b) for b in balances]


@router.get("/leave-requests", response_model=list[LeaveRequestOut])
def my_leave_requests(
    db: Session = Depends(get_db),
    employee: User = Depends(require_employee),
) -> list[LeaveRequestOut]:
    return list_employee_requests(db, employee)


@router.post(
    "/leave-requests",
    response_model=LeaveRequestOut,
    status_code=status.HTTP_201_CREATED,
)
def confirm_leave_request(
    body: LeaveRequestCreate,
    db: Session = Depends(get_db),
    employee: User = Depends(require_employee),
) -> LeaveRequestOut:
    return create_leave_request(db, employee=employee, data=body)
