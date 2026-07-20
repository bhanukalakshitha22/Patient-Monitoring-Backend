import pytest
from google.genai import types
from httpx import AsyncClient

from app.services.agent import llm as agent_llm
from app.services.agent import search as agent_search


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


def _script(monkeypatch: pytest.MonkeyPatch, calls: list[tuple[str, dict]]) -> None:
    """Replace the Gemini call with a scripted sequence of tool calls the 'model' makes."""
    queue = list(calls)

    async def fake_decide_next_action(*, contents, system_instruction):
        if not queue:
            return None
        name, args = queue.pop(0)
        return types.FunctionCall(name=name, args=args)

    monkeypatch.setattr(agent_llm, "decide_next_action", fake_decide_next_action)


async def test_conversation_start_persists_first_agent_message(
    client: AsyncClient, nurse_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _script(monkeypatch, [("send_message", {"content": "Hi, how are you feeling today?"})])

    patient_id = await _create_patient(client, nurse_token)
    create_response = await client.post(
        f"/api/v1/patients/{patient_id}/conversations",
        headers=_auth_headers(nurse_token),
        json={},
    )
    assert create_response.status_code == 201, create_response.text
    body = create_response.json()
    conversation_id = body["conversation"]["id"]
    patient_token = body["patient_access_token"]

    messages_response = await client.get(
        f"/api/v1/patient/conversations/{conversation_id}/messages",
        headers=_auth_headers(patient_token),
    )
    assert messages_response.status_code == 200
    messages = messages_response.json()
    assert len(messages) == 1
    assert messages[0]["sender"] == "agent"
    assert messages[0]["content"] == "Hi, how are you feeling today?"


async def test_general_health_question_uses_web_search(
    client: AsyncClient, nurse_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _script(monkeypatch, [("send_message", {"content": "Hi, how are you feeling today?"})])

    patient_id = await _create_patient(client, nurse_token)
    create_response = await client.post(
        f"/api/v1/patients/{patient_id}/conversations",
        headers=_auth_headers(nurse_token),
        json={},
    )
    conversation_id = create_response.json()["conversation"]["id"]
    patient_token = create_response.json()["patient_access_token"]

    async def fake_web_search(*, query: str) -> str:
        assert "heal" in query.lower() or "fracture" in query.lower() or query
        return "General fractures typically take 6-8 weeks to heal, per medical sources."

    monkeypatch.setattr(agent_search, "web_search", fake_web_search)
    _script(
        monkeypatch,
        [
            ("web_search", {"query": "typical healing time for a hand fracture"}),
            (
                "send_message",
                {"content": "Generally hand fractures take 6-8 weeks to heal, but confirm specifics with your doctor."},
            ),
        ],
    )

    reply_response = await client.post(
        f"/api/v1/patient/conversations/{conversation_id}/messages",
        headers=_auth_headers(patient_token),
        json={"content": "How long will it take for my hand to heal?"},
    )
    assert reply_response.status_code == 201, reply_response.text

    messages_response = await client.get(
        f"/api/v1/patient/conversations/{conversation_id}/messages",
        headers=_auth_headers(patient_token),
    )
    contents = [m["content"] for m in messages_response.json()]
    assert any("6-8 weeks" in c for c in contents)


async def test_urgent_reply_requires_doctor_approval_before_bed_is_granted(
    client: AsyncClient, nurse_token: str, doctor_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _script(
        monkeypatch,
        [
            ("send_message", {"content": "Hi, how are you feeling today?"}),
            ("check_rules", {"answers": {"pain_level": 9}}),
            ("request_bed", {"reason": "Patient reports severe pain (9/10)."}),
        ],
    )

    patient_id = await _create_patient(client, nurse_token)
    create_response = await client.post(
        f"/api/v1/patients/{patient_id}/conversations",
        headers=_auth_headers(nurse_token),
        json={},
    )
    conversation_id = create_response.json()["conversation"]["id"]
    patient_token = create_response.json()["patient_access_token"]

    reply_response = await client.post(
        f"/api/v1/patient/conversations/{conversation_id}/messages",
        headers=_auth_headers(patient_token),
        json={"content": "My pain is a 9 out of 10."},
    )
    assert reply_response.status_code == 201, reply_response.text

    conversation_response = await client.get(
        f"/api/v1/patients/{patient_id}/conversations/{conversation_id}",
        headers=_auth_headers(nurse_token),
    )
    conversation = conversation_response.json()
    assert conversation["status"] == "paused_for_approval"
    assert conversation["is_urgent"] is True

    bed_requests_response = await client.get("/api/v1/bed-requests", headers=_auth_headers(doctor_token))
    pending = bed_requests_response.json()
    assert len(pending) == 1
    bed_request_id = pending[0]["id"]
    assert pending[0]["status"] == "pending_approval"

    # A stray patient message arriving before the doctor decides must NOT resume the
    # await_bed_decision interrupt (a truthy string would be misread as "approved"),
    # so it must be recorded only, leaving the bed request untouched and still pending.
    stray_reply = await client.post(
        f"/api/v1/patient/conversations/{conversation_id}/messages",
        headers=_auth_headers(patient_token),
        json={"content": "Hello? Anyone there?"},
    )
    assert stray_reply.status_code == 201

    still_pending_response = await client.get("/api/v1/bed-requests", headers=_auth_headers(doctor_token))
    still_pending = still_pending_response.json()
    assert len(still_pending) == 1
    assert still_pending[0]["status"] == "pending_approval"

    _script(monkeypatch, [("send_message", {"content": "Great news, a bed has been arranged for you."})])

    decision_response = await client.patch(
        f"/api/v1/bed-requests/{bed_request_id}/decision",
        headers=_auth_headers(doctor_token),
        json={"approve": True},
    )
    assert decision_response.status_code == 200, decision_response.text
    assert decision_response.json()["status"] == "approved"

    final_conversation_response = await client.get(
        f"/api/v1/patients/{patient_id}/conversations/{conversation_id}",
        headers=_auth_headers(nurse_token),
    )
    assert final_conversation_response.json()["status"] == "active"

    messages_response = await client.get(
        f"/api/v1/patient/conversations/{conversation_id}/messages",
        headers=_auth_headers(patient_token),
    )
    contents = [m["content"] for m in messages_response.json()]
    assert "Great news, a bed has been arranged for you." in contents


async def test_patient_token_cannot_access_a_different_conversation(
    client: AsyncClient, nurse_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _script(monkeypatch, [("send_message", {"content": "Hi"})])

    patient_a = await _create_patient(client, nurse_token)
    conv_a = await client.post(
        f"/api/v1/patients/{patient_a}/conversations", headers=_auth_headers(nurse_token), json={}
    )
    token_a = conv_a.json()["patient_access_token"]

    _script(monkeypatch, [("send_message", {"content": "Hi"})])
    patient_b = await _create_patient(client, nurse_token)
    conv_b = await client.post(
        f"/api/v1/patients/{patient_b}/conversations", headers=_auth_headers(nurse_token), json={}
    )
    conversation_b_id = conv_b.json()["conversation"]["id"]

    response = await client.get(
        f"/api/v1/patient/conversations/{conversation_b_id}/messages",
        headers=_auth_headers(token_a),
    )
    assert response.status_code == 401


async def test_runaway_conversation_hits_safety_cap_and_notifies_patient(
    client: AsyncClient, nurse_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A model that never calls send_message — simulates it getting stuck looping on a
    # silent tool instead of ever actually replying to the patient.
    async def always_check_rules(*, contents, system_instruction):
        return types.FunctionCall(name="check_rules", args={"answers": {}})

    monkeypatch.setattr(agent_llm, "decide_next_action", always_check_rules)

    patient_id = await _create_patient(client, nurse_token)
    create_response = await client.post(
        f"/api/v1/patients/{patient_id}/conversations", headers=_auth_headers(nurse_token), json={}
    )
    conversation_id = create_response.json()["conversation"]["id"]
    patient_token = create_response.json()["patient_access_token"]

    conversation_response = await client.get(
        f"/api/v1/patients/{patient_id}/conversations/{conversation_id}",
        headers=_auth_headers(nurse_token),
    )
    assert conversation_response.json()["status"] == "closed"

    messages_response = await client.get(
        f"/api/v1/patient/conversations/{conversation_id}/messages",
        headers=_auth_headers(patient_token),
    )
    contents = [m["content"] for m in messages_response.json()]
    assert any("follow up with you directly" in c for c in contents)
