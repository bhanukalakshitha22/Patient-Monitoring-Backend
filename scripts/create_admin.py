"""Seed the first admin account. Run once after migrations: python scripts/create_admin.py

There is no open self-registration endpoint on purpose — further staff accounts
should be created by an admin through the (future) account-management endpoint.
"""

import asyncio
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db.models.staff_user import StaffRole  # noqa: E402
from app.db.session import AsyncSessionLocal  # noqa: E402
from app.services.crud import staff_user as staff_user_crud  # noqa: E402


async def main() -> None:
    email = input("Admin email: ").strip()
    full_name = input("Full name: ").strip()
    password = getpass.getpass("Password: ")
    confirm = getpass.getpass("Confirm password: ")

    if password != confirm:
        print("Passwords do not match.")
        return
    if len(password) < 8:
        print("Password must be at least 8 characters.")
        return

    async with AsyncSessionLocal() as db:
        existing = await staff_user_crud.get_by_email(db, email)
        if existing is not None:
            print(f"A staff user with email {email} already exists.")
            return

        user = await staff_user_crud.create_staff_user(
            db,
            email=email,
            password=password,
            full_name=full_name,
            role=StaffRole.ADMIN,
        )
        print(f"Created admin user {user.email} ({user.id})")


if __name__ == "__main__":
    asyncio.run(main())
