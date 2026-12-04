import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models.audit import AuditLog, TokenUsage
from app.models.user import User


def log_audit(
    db: Session,
    *,
    actor: User,
    action: str,
    resource_type: str | None = None,
    resource_id: str | uuid.UUID | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor.id,
        actor_email=actor.email,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        details=details,
    )
    db.add(entry)
    return entry


def log_token_usage(
    db: Session,
    *,
    user_id: uuid.UUID,
    model_name: str,
    operation: str,
    input_tokens: int,
    output_tokens: int,
    total_tokens: int | None = None,
    session_id: uuid.UUID | None = None,
) -> TokenUsage:
    resolved_total = (
        total_tokens if total_tokens is not None else input_tokens + output_tokens
    )
    entry = TokenUsage(
        user_id=user_id,
        session_id=session_id,
        model_name=model_name,
        operation=operation,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=resolved_total,
    )
    db.add(entry)
    return entry
