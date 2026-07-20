import os
from pathlib import Path

from cryptography.fernet import Fernet

_TEST_DB_PATH = Path(__file__).resolve().parent / "test.db"
_TEST_DB_PATH.unlink(missing_ok=True)

os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TEST_DB_PATH}"
os.environ["JWT_SECRET"] = "test-secret"
os.environ["FILE_ENCRYPTION_KEY"] = Fernet.generate_key().decode()
os.environ["GEMINI_API_KEY"] = "test-key"
os.environ["UPLOAD_DIR"] = "./test_uploads"
# app.core.config loads .env (for LangSmith's own env-var-based config, among others) —
# set this before that happens so real tracing credentials never apply to test runs.
os.environ["LANGSMITH_TRACING"] = "false"

import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.models.staff_user import StaffRole  # noqa: E402
from app.db.session import AsyncSessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services.crud import staff_user as staff_user_crud  # noqa: E402


@pytest_asyncio.fixture(autouse=True)
async def _prepare_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


async def _create_staff_and_login(client: AsyncClient, role: StaffRole, email: str) -> str:
    password = "password123"
    async with AsyncSessionLocal() as db:
        await staff_user_crud.create_staff_user(
            db, email=email, password=password, full_name="Test User", role=role
        )
    response = await client.post(
        "/api/v1/auth/login", data={"username": email, "password": password}
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


@pytest_asyncio.fixture
async def nurse_token(client: AsyncClient) -> str:
    return await _create_staff_and_login(client, StaffRole.NURSE, "nurse@example.com")


@pytest_asyncio.fixture
async def admin_token(client: AsyncClient) -> str:
    return await _create_staff_and_login(client, StaffRole.ADMIN, "admin@example.com")


@pytest_asyncio.fixture
async def doctor_token(client: AsyncClient) -> str:
    return await _create_staff_and_login(client, StaffRole.DOCTOR, "doctor@example.com")
