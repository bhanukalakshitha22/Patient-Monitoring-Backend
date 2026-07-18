import pytest
from httpx import AsyncClient

from app.services.extraction import gemini_client
from app.services.extraction.report_types import ClassificationResult

FAKE_PDF_BYTES = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj\n<< >>\nendobj\ntrailer\n<< >>\n%%EOF"


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _create_patient(client: AsyncClient, token: str) -> str:
    response = await client.post(
        "/api/v1/patients",
        headers=_auth_headers(token),
        json={
            "full_name": "Jane Doe",
            "contact": "+1-555-0100",
            "condition": "Hypertension",
            "language": "en",
            "consent_given": True,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def test_create_patient_requires_auth(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/patients",
        json={"full_name": "Jane Doe", "contact": "x", "consent_given": True},
    )
    assert response.status_code == 401


async def test_create_patient_records_consent(client: AsyncClient, nurse_token: str) -> None:
    patient_id = await _create_patient(client, nurse_token)
    response = await client.get(f"/api/v1/patients/{patient_id}", headers=_auth_headers(nurse_token))
    assert response.status_code == 200
    body = response.json()
    assert body["consent_given"] is True
    assert body["consent_recorded_at"] is not None


async def test_upload_rejects_unsupported_file_type(client: AsyncClient, nurse_token: str) -> None:
    patient_id = await _create_patient(client, nurse_token)
    response = await client.post(
        f"/api/v1/patients/{patient_id}/reports",
        headers=_auth_headers(nurse_token),
        files={"file": ("notes.txt", b"just plain text", "text/plain")},
    )
    assert response.status_code == 400


async def test_upload_rejects_oversized_file(client: AsyncClient, nurse_token: str, monkeypatch) -> None:
    from app.core import config

    config.get_settings.cache_clear()
    monkeypatch.setenv("MAX_UPLOAD_MB", "0")
    config.get_settings.cache_clear()

    patient_id = await _create_patient(client, nurse_token)
    response = await client.post(
        f"/api/v1/patients/{patient_id}/reports",
        headers=_auth_headers(nurse_token),
        files={"file": ("report.pdf", FAKE_PDF_BYTES, "application/pdf")},
    )
    assert response.status_code == 413

    config.get_settings.cache_clear()


async def test_upload_extract_and_confirm_flow(
    client: AsyncClient, nurse_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_generate_structured(*, file_bytes, mime_type, prompt, response_schema):
        if response_schema is ClassificationResult:
            from app.db.models.report import ReportType

            return ClassificationResult(report_type=ReportType.PRESCRIPTION, confidence=0.95)
        return response_schema()

    monkeypatch.setattr(gemini_client, "generate_structured", fake_generate_structured)

    patient_id = await _create_patient(client, nurse_token)
    upload_response = await client.post(
        f"/api/v1/patients/{patient_id}/reports",
        headers=_auth_headers(nurse_token),
        files={"file": ("report.pdf", FAKE_PDF_BYTES, "application/pdf")},
    )
    assert upload_response.status_code == 201, upload_response.text
    report_id = upload_response.json()["id"]

    get_response = await client.get(
        f"/api/v1/reports/{report_id}", headers=_auth_headers(nurse_token)
    )
    assert get_response.status_code == 200
    body = get_response.json()
    assert body["report_type"] == "prescription"
    assert body["extraction_status"] == "extracted"

    confirm_response = await client.patch(
        f"/api/v1/reports/{report_id}/confirm",
        headers=_auth_headers(nurse_token),
        json={"confirmed_data": {"prescribing_doctor": "Dr. Smith"}},
    )
    assert confirm_response.status_code == 200
    confirmed = confirm_response.json()
    assert confirmed["confirmed_data"] == {"prescribing_doctor": "Dr. Smith"}
    assert confirmed["confirmed_by"] is not None
    assert confirmed["confirmed_at"] is not None


async def test_low_confidence_classification_needs_review(
    client: AsyncClient, nurse_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_generate_structured(*, file_bytes, mime_type, prompt, response_schema):
        from app.db.models.report import ReportType

        return ClassificationResult(report_type=ReportType.BLOOD_REPORT, confidence=0.2)

    monkeypatch.setattr(gemini_client, "generate_structured", fake_generate_structured)

    patient_id = await _create_patient(client, nurse_token)
    upload_response = await client.post(
        f"/api/v1/patients/{patient_id}/reports",
        headers=_auth_headers(nurse_token),
        files={"file": ("report.pdf", FAKE_PDF_BYTES, "application/pdf")},
    )
    report_id = upload_response.json()["id"]

    get_response = await client.get(
        f"/api/v1/reports/{report_id}", headers=_auth_headers(nurse_token)
    )
    assert get_response.json()["extraction_status"] == "needs_review"
