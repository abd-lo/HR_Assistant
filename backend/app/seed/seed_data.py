import asyncio
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.db.database import SessionLocal, init_db
from app.models.leave import LeaveBalance, LeaveType
from app.models.policy import PolicyDocument
from app.models.user import User, UserRole
from app.services.policy_service import create_policy

POLICIES_DIR = Path(__file__).parent / "policies"

SEED_USERS = [
    ("admin@company.com", "Admin User", "admin123", UserRole.ADMIN, None),
    ("hr@company.com", "Hannah HR", "hr123", UserRole.HR, None),
    (
        "alice@company.com",
        "Alice Johnson",
        "employee123",
        UserRole.EMPLOYEE,
        {
            LeaveType.ANNUAL: (Decimal("20.0"), Decimal("3.0")),
            LeaveType.SICK: (Decimal("10.0"), Decimal("1.0")),
            LeaveType.UNPAID: (Decimal("15.0"), Decimal("0.0")),
        },
    ),
    (
        "bob@company.com",
        "Bob Smith",
        "employee123",
        UserRole.EMPLOYEE,
        {
            LeaveType.ANNUAL: (Decimal("20.0"), Decimal("0.0")),
            LeaveType.SICK: (Decimal("10.0"), Decimal("0.0")),
            LeaveType.UNPAID: (Decimal("15.0"), Decimal("0.0")),
        },
    ),
]

POLICY_TITLES = {
    "leave_policy.txt": "Company Leave Policy",
    "remote_work_policy.md": "Remote & Hybrid Work Policy",
    "expenses_and_benefits_policy.md": "Expenses, Stipends & Benefits Policy",
}


async def seed() -> None:
    init_db()
    db = SessionLocal()
    try:
        users_by_email: dict[str, User] = {}
        for email, full_name, password, role, balances in SEED_USERS:
            user = db.scalar(
                select(User).where(User.email == email, User.is_active.is_(True))
            )
            if not user:
                user = User(
                    email=email,
                    full_name=full_name,
                    hashed_password=hash_password(password),
                    role=role,
                    is_active=True,
                )
                db.add(user)
                db.flush()
                if balances:
                    for leave_type, (total, used) in balances.items():
                        db.add(
                            LeaveBalance(
                                employee_id=user.id,
                                leave_type=leave_type,
                                total_days=total,
                                used_days=used,
                            )
                        )
                print(f"Created {role.value}: {email} (password: {password})")
            else:
                print(f"User already exists: {email}")
            users_by_email[email] = user

        db.commit()

        if not settings.GEMINI_API_KEY:
            print(
                "GEMINI_API_KEY not set — skipped embedding sample policies. "
                "Set GEMINI_API_KEY and re-run to seed policies."
            )
            return

        hr_user = users_by_email["hr@company.com"]
        for file_path in sorted(POLICIES_DIR.iterdir()):
            if file_path.suffix not in {".txt", ".md"}:
                continue
            title = POLICY_TITLES.get(
                file_path.name, file_path.stem.replace("_", " ").title()
            )
            existing = db.scalar(
                select(PolicyDocument).where(PolicyDocument.title == title)
            )
            if existing:
                print(f"Policy already exists: {title}")
                continue
            content = file_path.read_text(encoding="utf-8")
            await create_policy(db, title=title, content=content, hr_user=hr_user)
            print(f"Seeded & embedded policy: {title}")
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(seed())
