import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.models.staff_user import StaffRole, StaffUser
from app.db.session import get_db
from app.schemas.nurse_alert import NurseAlertResponse
from app.services.audit import write_audit_log
from app.services.crud import nurse_alert as nurse_alert_crud

router = APIRouter(prefix="/nurse-alerts", tags=["nurse-alerts"])

_NURSE_OR_ADMIN = require_role(StaffRole.NURSE, StaffRole.ADMIN)


@router.get("", response_model=list[NurseAlertResponse])
async def list_open_nurse_alerts(
    current_user: StaffUser = Depends(_NURSE_OR_ADMIN),
    db: AsyncSession = Depends(get_db),
) -> list[NurseAlertResponse]:
    return await nurse_alert_crud.list_open(db)


@router.patch("/{alert_id}/acknowledge", response_model=NurseAlertResponse)
async def acknowledge_nurse_alert(
    alert_id: uuid.UUID,
    current_user: StaffUser = Depends(_NURSE_OR_ADMIN),
    db: AsyncSession = Depends(get_db),
) -> NurseAlertResponse:
    alert = await nurse_alert_crud.get_by_id(db, alert_id)
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Nurse alert not found")

    alert = await nurse_alert_crud.acknowledge(db, alert=alert, acknowledged_by=current_user.id)

    await write_audit_log(
        db,
        actor_id=current_user.id,
        action="nurse_alert_acknowledged",
        entity_type="nurse_alert",
        entity_id=str(alert.id),
    )
    return alert
