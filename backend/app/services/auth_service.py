from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.models.user import User


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    normalized_email = email.strip().lower()
    user = db.scalar(
        select(User).where(User.email == normalized_email, User.is_active.is_(True))
    )
    if not user or not verify_password(password, user.hashed_password):
        return None
    return user
