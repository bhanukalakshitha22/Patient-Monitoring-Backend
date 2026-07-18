from httpx import AsyncClient

from app.db.models.staff_user import StaffRole
from app.db.session import AsyncSessionLocal
from app.services.crud import staff_user as staff_user_crud


async def test_login_success(client: AsyncClient) -> None:
    async with AsyncSessionLocal() as db:
        await staff_user_crud.create_staff_user(
            db, email="a@example.com", password="password123", full_name="A", role=StaffRole.NURSE
        )

    response = await client.post(
        "/api/v1/auth/login", data={"username": "a@example.com", "password": "password123"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]


async def test_login_rejects_wrong_password(client: AsyncClient) -> None:
    async with AsyncSessionLocal() as db:
        await staff_user_crud.create_staff_user(
            db, email="b@example.com", password="password123", full_name="B", role=StaffRole.NURSE
        )

    response = await client.post(
        "/api/v1/auth/login", data={"username": "b@example.com", "password": "wrong"}
    )
    assert response.status_code == 401


async def test_me_requires_token(client: AsyncClient) -> None:
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401


async def test_me_returns_current_user(client: AsyncClient, nurse_token: str) -> None:
    response = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {nurse_token}"}
    )
    assert response.status_code == 200
    assert response.json()["role"] == "nurse"
