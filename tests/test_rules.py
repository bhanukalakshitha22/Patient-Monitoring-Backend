import uuid

from httpx import AsyncClient

from app.db.models.rule import RuleAction, RuleOperator
from app.db.session import AsyncSessionLocal
from app.services.agent import tools
from app.services.crud import rule as rule_crud


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _create_patient(client: AsyncClient, token: str, *, condition: str) -> str:
    response = await client.post(
        "/api/v1/patients",
        headers=_auth_headers(token),
        json={
            "full_name": "Jane Doe",
            "contact": "+1-555-0100",
            "condition": condition,
            "language": "en",
            "consent_given": True,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def test_patient_specific_rule_takes_priority_over_condition_rule(
    client: AsyncClient, nurse_token: str
) -> None:
    patient_id = uuid.UUID(await _create_patient(client, nurse_token, condition="Hypertension"))
    other_patient_id = uuid.UUID(await _create_patient(client, nurse_token, condition="Hypertension"))

    async with AsyncSessionLocal() as db:
        # Broad rule for anyone with Hypertension: only flag at pain_level >= 8.
        await rule_crud.create_rule(
            db,
            name="Hypertension default",
            field="pain_level",
            operator=RuleOperator.GTE,
            value=8,
            action=RuleAction.FLAG_URGENT,
            condition_scope="Hypertension",
            patient_id=None,
            created_by=None,
        )
        # Patient-specific override: for THIS patient only, be more sensitive (flag at >= 4).
        await rule_crud.create_rule(
            db,
            name="Extra sensitive for this patient",
            field="pain_level",
            operator=RuleOperator.GTE,
            value=4,
            action=RuleAction.FLAG_URGENT,
            condition_scope=None,
            patient_id=patient_id,
            created_by=None,
        )

    async with AsyncSessionLocal() as db:
        # This specific patient should be flagged at pain_level=5 — above their personal
        # threshold (4) even though it's below the broad Hypertension threshold (8).
        result = await tools.check_rules(db, patient_id=patient_id, answers={"pain_level": 5})
        assert result["suggested_actions"] == ["flag_urgent"]

        # A different patient with the same condition and same pain level should NOT be
        # flagged — the patient-specific rule must not leak to anyone else.
        other_result = await tools.check_rules(
            db, patient_id=other_patient_id, answers={"pain_level": 5}
        )
        assert other_result["suggested_actions"] == []
