import time
import uuid
from datetime import datetime, timezone

from fastapi import Depends, HTTPException, Request, status
from redis.asyncio import Redis
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_current_user
from app.db.database import get_db
from app.db.redis import get_redis
from app.models.audit import AuditLog
from app.models.user import User

DAILY_BUDGET_TTL_SECONDS = 86400
LOGIN_RATE_LIMIT_PER_MINUTE = 10


async def check_login_rate_limit(
    request: Request,
    r: Redis = Depends(get_redis),
) -> None:
    window = settings.CHAT_RATE_LIMIT_WINDOW_SECONDS
    client_ip = request.client.host if request.client else "unknown"
    bucket = int(time.time() // window)
    key = f"rl:login:{client_ip}:{bucket}"

    async with r.pipeline(transaction=True) as pipe:
        pipe.incr(key)
        pipe.expire(key, window)
        count, _ = await pipe.execute()

    if count > LOGIN_RATE_LIMIT_PER_MINUTE:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please wait a minute and try again.",
            headers={"Retry-After": str(window)},
        )


def _daily_budget_key(user_id: uuid.UUID | str) -> str:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return f"budget:tokens:{user_id}:{today}"


async def add_tokens_to_daily_budget(
    r: Redis, user_id: uuid.UUID | str, tokens: int
) -> None:
    if tokens <= 0:
        return
    key = _daily_budget_key(user_id)
    async with r.pipeline(transaction=True) as pipe:
        pipe.incrby(key, tokens)
        pipe.expire(key, DAILY_BUDGET_TTL_SECONDS)
        await pipe.execute()


async def check_chat_rate_limit(
    current_user: User = Depends(get_current_user),
    r: Redis = Depends(get_redis),
    db: Session = Depends(get_db),
) -> None:
    window = settings.CHAT_RATE_LIMIT_WINDOW_SECONDS
    limit = settings.CHAT_RATE_LIMIT_PER_MINUTE
    bucket = int(time.time() // window)
    key = f"rl:chat:{current_user.id}:{bucket}"

    async with r.pipeline(transaction=True) as pipe:
        pipe.incr(key)
        pipe.expire(key, window)
        count, _ = await pipe.execute()

    if count > limit:
        db.add(
            AuditLog(
                actor_id=current_user.id,
                actor_email=current_user.email,
                action="RATE_LIMIT_HIT",
                resource_type="chat",
                details={"count": count, "limit": limit, "window_seconds": window},
            )
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please wait a minute before sending more messages.",
            headers={"Retry-After": str(window)},
        )

    used_tokens = int(await r.get(_daily_budget_key(current_user.id)) or 0)
    if used_tokens >= settings.DAILY_TOKEN_BUDGET_PER_USER:
        db.add(
            AuditLog(
                actor_id=current_user.id,
                actor_email=current_user.email,
                action="TOKEN_BUDGET_EXCEEDED",
                resource_type="chat",
                details={
                    "used_tokens": used_tokens,
                    "daily_budget": settings.DAILY_TOKEN_BUDGET_PER_USER,
                },
            )
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Daily AI token budget exceeded. Please try again tomorrow.",
        )
