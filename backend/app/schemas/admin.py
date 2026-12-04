import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.user import UserRole


class CreateUserRequest(BaseModel):
    email: str
    full_name: str
    password: str
    role: UserRole


class AdminUserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserTokenSummary(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    input_tokens: int
    output_tokens: int
    total_tokens: int
    call_count: int


class TokenUsageDashboardOut(BaseModel):
    total_tokens: int
    users: list[UserTokenSummary]


class AuditLogOut(BaseModel):
    id: uuid.UUID
    actor_id: uuid.UUID
    actor_email: str
    action: str
    resource_type: str | None
    resource_id: str | None
    details: dict[str, Any] | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
