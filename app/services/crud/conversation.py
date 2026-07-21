import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.conversation import Conversation, ConversationStatus


async def create_conversation(
    db: AsyncSession,
    *,
    patient_id: uuid.UUID,
    report_id: uuid.UUID | None,
    started_by: uuid.UUID,
) -> Conversation:
    conversation_id = uuid.uuid4()
    conversation = Conversation(
        id=conversation_id,
        patient_id=patient_id,
        report_id=report_id,
        started_by=started_by,
        status=ConversationStatus.ACTIVE,
        langgraph_thread_id=str(conversation_id),
    )
    db.add(conversation)
    await db.commit()
    await db.refresh(conversation)
    return conversation


async def get_by_id(db: AsyncSession, conversation_id: uuid.UUID) -> Conversation | None:
    return await db.get(Conversation, conversation_id)


async def list_for_patient(db: AsyncSession, patient_id: uuid.UUID) -> list[Conversation]:
    result = await db.execute(
        select(Conversation)
        .where(Conversation.patient_id == patient_id)
        .order_by(Conversation.created_at.desc())
    )
    return list(result.scalars().all())


async def set_status(
    db: AsyncSession, *, conversation: Conversation, status: ConversationStatus
) -> Conversation:
    conversation.status = status
    if status == ConversationStatus.CLOSED:
        conversation.closed_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(conversation)
    return conversation


async def flag_urgent(db: AsyncSession, *, conversation: Conversation, reason: str) -> Conversation:
    conversation.is_urgent = True
    conversation.urgent_reason = reason
    await db.commit()
    await db.refresh(conversation)
    return conversation
