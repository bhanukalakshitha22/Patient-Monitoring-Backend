import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.bed_request import BedRequest, BedRequestStatus


async def create_bed_request(
    db: AsyncSession,
    *,
    patient_id: uuid.UUID,
    reason: str,
    conversation_id: uuid.UUID | None = None,
    report_id: uuid.UUID | None = None,
) -> BedRequest:
    bed_request = BedRequest(
        patient_id=patient_id,
        conversation_id=conversation_id,
        report_id=report_id,
        reason=reason,
    )
    db.add(bed_request)
    await db.commit()
    await db.refresh(bed_request)
    return bed_request


async def get_by_id(db: AsyncSession, bed_request_id: uuid.UUID) -> BedRequest | None:
    return await db.get(BedRequest, bed_request_id)


async def list_pending(db: AsyncSession) -> list[BedRequest]:
    result = await db.execute(
        select(BedRequest)
        .where(BedRequest.status == BedRequestStatus.PENDING_APPROVAL)
        .order_by(BedRequest.created_at)
    )
    return list(result.scalars().all())


async def list_all(db: AsyncSession) -> list[BedRequest]:
    result = await db.execute(select(BedRequest).order_by(BedRequest.created_at.desc()))
    return list(result.scalars().all())


async def decide(
    db: AsyncSession,
    *,
    bed_request: BedRequest,
    status: BedRequestStatus,
    decided_by: uuid.UUID,
) -> BedRequest:
    bed_request.status = status
    bed_request.decided_by = decided_by
    bed_request.decided_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(bed_request)
    return bed_request
