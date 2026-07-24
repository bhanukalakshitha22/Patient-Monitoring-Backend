import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.models.bed_request import BedRequestStatus
from app.db.models.conversation import ConversationStatus
from app.db.models.staff_user import StaffRole, StaffUser
from app.db.session import get_db
from app.schemas.bed_request import BedRequestDecisionRequest, BedRequestResponse
from app.services.agent import runner
from app.services.audit import write_audit_log
from app.services.crud import bed_request as bed_request_crud
from app.services.crud import conversation as conversation_crud

router = APIRouter(prefix="/bed-requests", tags=["bed-requests"])

_DOCTOR = require_role(StaffRole.DOCTOR)
# Nurse/admin can see bed request details (read-only) — only a doctor decides one.
_ANY_STAFF_READ = require_role(StaffRole.NURSE, StaffRole.DOCTOR, StaffRole.ADMIN)


@router.get("", response_model=list[BedRequestResponse])
async def list_bed_requests(
    current_user: StaffUser = Depends(_ANY_STAFF_READ),
    db: AsyncSession = Depends(get_db),
) -> list[BedRequestResponse]:
    """Returns pending, approved, and rejected requests — the frontend splits them into
    tabs (see pages/BedRequestsPage.tsx)."""
    return await bed_request_crud.list_all(db)


@router.patch("/{bed_request_id}/decision", response_model=BedRequestResponse)
async def decide_bed_request(
    bed_request_id: uuid.UUID,
    payload: BedRequestDecisionRequest,
    background_tasks: BackgroundTasks,
    current_user: StaffUser = Depends(_DOCTOR),
    db: AsyncSession = Depends(get_db),
) -> BedRequestResponse:
    bed_request = await bed_request_crud.get_by_id(db, bed_request_id)
    if bed_request is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bed request not found")
    if bed_request.status != BedRequestStatus.PENDING_APPROVAL:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="This bed request has already been decided."
        )

    new_status = BedRequestStatus.APPROVED if payload.approve else BedRequestStatus.REJECTED
    bed_request = await bed_request_crud.decide(
        db, bed_request=bed_request, status=new_status, decided_by=current_user.id
    )

    conversation = await conversation_crud.get_by_id(db, bed_request.conversation_id)
    if conversation is not None:
        await conversation_crud.set_status(db, conversation=conversation, status=ConversationStatus.ACTIVE)

    await write_audit_log(
        db,
        actor_id=current_user.id,
        action="bed_request_decided",
        entity_type="bed_request",
        entity_id=str(bed_request.id),
        metadata={"approved": payload.approve},
    )

    background_tasks.add_task(
        runner.resume_bed_decision,
        conversation_id=bed_request.conversation_id,
        approved=payload.approve,
        bed_request_id=bed_request.id,
    )

    return bed_request
