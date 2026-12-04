import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, computed_field

from app.models.leave import LeaveStatus, LeaveType


class LeaveBalanceOut(BaseModel):
    leave_type: LeaveType
    total_days: Decimal
    used_days: Decimal

    @computed_field
    @property
    def remaining_days(self) -> Decimal:
        return self.total_days - self.used_days

    model_config = ConfigDict(from_attributes=True)


class LeaveRequestCreate(BaseModel):
    leave_type: LeaveType
    start_date: date
    end_date: date
    reason: str | None = None


class LeaveRequestOut(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    employee_name: str | None = None
    employee_email: str | None = None
    leave_type: LeaveType
    start_date: date
    end_date: date
    reason: str | None
    status: LeaveStatus
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LeaveRequestReview(BaseModel):
    status: LeaveStatus
