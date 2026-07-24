import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.conversation import ConversationStatus
from app.db.models.message import MessageSender
from app.db.models.report import ReportType
from app.services.agent.rules import evaluate_rules
from app.services.audit import write_audit_log
from app.services.crud import bed_request as bed_request_crud
from app.services.crud import conversation as conversation_crud
from app.services.crud import message as message_crud
from app.services.crud import nurse_alert as nurse_alert_crud
from app.services.crud import patient as patient_crud
from app.services.crud import report as report_crud
from app.services.crud import rule as rule_crud


_CONTEXT_REPORT_TYPES = [
    ReportType.DISCHARGE_SUMMARY,
    ReportType.PRESCRIPTION,
    ReportType.BLOOD_REPORT,
    ReportType.SCAN,
]


async def read_report(db: AsyncSession, *, patient_id: uuid.UUID) -> dict[str, Any]:
    # Fetch the latest report of EACH recognized type, not just whichever report was
    # uploaded most recently overall — otherwise a newer blood-report follow-up would
    # silently displace the discharge summary (which has the diagnosis/meds/follow-up
    # instructions/wound care the agent should ground check-in questions on), and a
    # prescription or scan would likewise get dropped just because something else was
    # uploaded after it.
    reports_by_type: dict[str, Any] = {}
    for report_type in _CONTEXT_REPORT_TYPES:
        report = await report_crud.get_latest_by_type_for_patient(db, patient_id, report_type)
        reports_by_type[report_type.value] = report.raw_extraction if report else None

    if not any(reports_by_type.values()):
        return {"found": False}
    return {"found": True, "reports": reports_by_type}


async def send_message(db: AsyncSession, *, conversation_id: uuid.UUID, content: str) -> dict[str, Any]:
    message = await message_crud.create_message(
        db, conversation_id=conversation_id, sender=MessageSender.AGENT, content=content
    )
    return {"sent": True, "message_id": str(message.id)}


async def check_rules(
    db: AsyncSession, *, patient_id: uuid.UUID, answers: dict[str, Any]
) -> dict[str, Any]:
    patient = await patient_crud.get_by_id(db, patient_id)
    condition_scope = patient.condition if patient else None
    rules = await rule_crud.list_active(db, patient_id=patient_id, condition_scope=condition_scope)
    matched = evaluate_rules(rules, answers)
    return {
        "matched_rules": [{"name": r.name, "action": r.action.value, "field": r.field} for r in matched],
        "suggested_actions": sorted({r.action.value for r in matched}),
    }


async def flag_urgent(db: AsyncSession, *, conversation_id: uuid.UUID, reason: str) -> dict[str, Any]:
    conversation = await conversation_crud.get_by_id(db, conversation_id)
    if conversation is None:
        return {"flagged": False}
    await conversation_crud.flag_urgent(db, conversation=conversation, reason=reason)
    await write_audit_log(
        db,
        actor_id=None,
        action="conversation_flagged_urgent",
        entity_type="conversation",
        entity_id=str(conversation_id),
        metadata={"reason": reason},
    )
    return {"flagged": True}


async def request_bed(
    db: AsyncSession, *, patient_id: uuid.UUID, conversation_id: uuid.UUID, reason: str
) -> dict[str, Any]:
    bed_request = await bed_request_crud.create_bed_request(
        db, patient_id=patient_id, conversation_id=conversation_id, reason=reason
    )
    conversation = await conversation_crud.get_by_id(db, conversation_id)
    if conversation is not None:
        await conversation_crud.flag_urgent(db, conversation=conversation, reason=reason)
        await conversation_crud.set_status(
            db, conversation=conversation, status=ConversationStatus.PAUSED_FOR_APPROVAL
        )
    await write_audit_log(
        db,
        actor_id=None,
        action="bed_requested",
        entity_type="bed_request",
        entity_id=str(bed_request.id),
        metadata={"patient_id": str(patient_id), "reason": reason},
    )
    return {"bed_request_id": str(bed_request.id), "status": bed_request.status.value}


async def alert_nurse(
    db: AsyncSession, *, patient_id: uuid.UUID, conversation_id: uuid.UUID, message: str
) -> dict[str, Any]:
    alert = await nurse_alert_crud.create_nurse_alert(
        db, patient_id=patient_id, conversation_id=conversation_id, message=message
    )
    await write_audit_log(
        db,
        actor_id=None,
        action="nurse_alerted",
        entity_type="nurse_alert",
        entity_id=str(alert.id),
        metadata={"patient_id": str(patient_id)},
    )
    return {"alert_id": str(alert.id)}
