import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_patient, require_role
from app.core.security import TokenType, create_token
from app.db.models.conversation import ConversationStatus
from app.db.models.message import MessageSender
from app.db.models.patient import Patient
from app.db.models.staff_user import StaffRole, StaffUser
from app.db.session import get_db
from app.schemas.conversation import (
    ConversationCreateRequest,
    ConversationCreateResponse,
    ConversationResponse,
)
from app.schemas.message import MessageCreateRequest, MessageResponse
from app.services.agent import runner
from app.services.audit import write_audit_log
from app.services.crud import conversation as conversation_crud
from app.services.crud import message as message_crud
from app.services.crud import patient as patient_crud

router = APIRouter(tags=["conversations"])

_NURSE_OR_ADMIN = require_role(StaffRole.NURSE, StaffRole.ADMIN)
# Doctors can view conversation transcripts for context, but only nurse/admin start one.
_ANY_STAFF_READ = require_role(StaffRole.NURSE, StaffRole.DOCTOR, StaffRole.ADMIN)


@router.post(
    "/patients/{patient_id}/conversations",
    response_model=ConversationCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    patient_id: uuid.UUID,
    payload: ConversationCreateRequest,
    background_tasks: BackgroundTasks,
    current_user: StaffUser = Depends(_NURSE_OR_ADMIN),
    db: AsyncSession = Depends(get_db),
) -> ConversationCreateResponse:
    patient = await patient_crud.get_by_id(db, patient_id)
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
    if not patient.consent_given:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Patient consent must be recorded before starting a conversation.",
        )

    conversation = await conversation_crud.create_conversation(
        db, patient_id=patient_id, report_id=payload.report_id, started_by=current_user.id
    )

    await write_audit_log(
        db,
        actor_id=current_user.id,
        action="conversation_started",
        entity_type="conversation",
        entity_id=str(conversation.id),
        metadata={"patient_id": str(patient_id)},
    )

    patient_token = create_token(patient.id, TokenType.PATIENT_ACCESS, conversation_id=conversation.id)

    background_tasks.add_task(
        runner.start_conversation, conversation_id=conversation.id, patient_id=patient.id
    )

    return ConversationCreateResponse(conversation=conversation, patient_access_token=patient_token)


@router.get("/patients/{patient_id}/conversations/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    patient_id: uuid.UUID,
    conversation_id: uuid.UUID,
    current_user: StaffUser = Depends(_ANY_STAFF_READ),
    db: AsyncSession = Depends(get_db),
) -> ConversationResponse:
    conversation = await conversation_crud.get_by_id(db, conversation_id)
    if conversation is None or conversation.patient_id != patient_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return conversation


@router.get(
    "/patients/{patient_id}/conversations", response_model=list[ConversationResponse]
)
async def list_patient_conversations(
    patient_id: uuid.UUID,
    current_user: StaffUser = Depends(_ANY_STAFF_READ),
    db: AsyncSession = Depends(get_db),
) -> list[ConversationResponse]:
    patient = await patient_crud.get_by_id(db, patient_id)
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
    return await conversation_crud.list_for_patient(db, patient_id)


@router.get(
    "/patients/{patient_id}/conversations/{conversation_id}/messages",
    response_model=list[MessageResponse],
)
async def list_conversation_messages_for_staff(
    patient_id: uuid.UUID,
    conversation_id: uuid.UUID,
    current_user: StaffUser = Depends(_ANY_STAFF_READ),
    db: AsyncSession = Depends(get_db),
) -> list[MessageResponse]:
    conversation = await conversation_crud.get_by_id(db, conversation_id)
    if conversation is None or conversation.patient_id != patient_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return await message_crud.list_messages(db, conversation_id=conversation_id)


@router.get(
    "/patient/conversations/{conversation_id}/messages",
    response_model=list[MessageResponse],
)
async def list_conversation_messages(
    conversation_id: uuid.UUID,
    patient: Patient = Depends(get_current_patient),
    db: AsyncSession = Depends(get_db),
) -> list[MessageResponse]:
    conversation = await conversation_crud.get_by_id(db, conversation_id)
    if conversation is None or conversation.patient_id != patient.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return await message_crud.list_messages(db, conversation_id=conversation_id)


@router.post(
    "/patient/conversations/{conversation_id}/messages",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def post_conversation_message(
    conversation_id: uuid.UUID,
    payload: MessageCreateRequest,
    background_tasks: BackgroundTasks,
    patient: Patient = Depends(get_current_patient),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    conversation = await conversation_crud.get_by_id(db, conversation_id)
    if conversation is None or conversation.patient_id != patient.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    message = await message_crud.create_message(
        db, conversation_id=conversation_id, sender=MessageSender.PATIENT, content=payload.content
    )

    # Only forward to the agent graph when it's actually waiting on the patient. If the
    # conversation is paused_for_approval, the graph's next pending interrupt is
    # await_bed_decision (expecting a doctor's decision) — resuming it with patient text
    # here would be misread as a decision and silently bypass the approval gate.
    if conversation.status == ConversationStatus.ACTIVE:
        background_tasks.add_task(
            runner.submit_patient_reply, conversation_id=conversation_id, text=payload.content
        )
    return message
