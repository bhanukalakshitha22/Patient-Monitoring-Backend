import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.nurse_alert import NurseAlert, NurseAlertStatus


async def create_nurse_alert(
    db: AsyncSession,
    *,
    patient_id: uuid.UUID,
    message: str,
    conversation_id: uuid.UUID | None = None,
    report_id: uuid.UUID | None = None,
) -> NurseAlert:
    alert = NurseAlert(
        patient_id=patient_id,
        conversation_id=conversation_id,
        report_id=report_id,
        message=message,
    )
    db.add(alert)
    await db.commit()
    await db.refresh(alert)
    return alert


async def get_by_id(db: AsyncSession, alert_id: uuid.UUID) -> NurseAlert | None:
    return await db.get(NurseAlert, alert_id)


async def list_open(db: AsyncSession) -> list[NurseAlert]:
    result = await db.execute(
        select(NurseAlert).where(NurseAlert.status == NurseAlertStatus.OPEN).order_by(NurseAlert.created_at)
    )
    return list(result.scalars().all())


async def list_all(db: AsyncSession) -> list[NurseAlert]:
    result = await db.execute(select(NurseAlert).order_by(NurseAlert.created_at.desc()))
    return list(result.scalars().all())


async def acknowledge(db: AsyncSession, *, alert: NurseAlert, acknowledged_by: uuid.UUID) -> NurseAlert:
    alert.status = NurseAlertStatus.ACKNOWLEDGED
    alert.acknowledged_by = acknowledged_by
    alert.acknowledged_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(alert)
    return alert
