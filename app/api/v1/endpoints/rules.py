import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.models.staff_user import StaffRole, StaffUser
from app.db.session import get_db
from app.schemas.rule import RuleCreateRequest, RuleResponse
from app.services.audit import write_audit_log
from app.services.crud import rule as rule_crud

router = APIRouter(prefix="/rules", tags=["rules"])

_DOCTOR_OR_ADMIN = require_role(StaffRole.DOCTOR, StaffRole.ADMIN)


@router.get("", response_model=list[RuleResponse])
async def list_rules(
    patient_id: uuid.UUID | None = None,
    current_user: StaffUser = Depends(_DOCTOR_OR_ADMIN),
    db: AsyncSession = Depends(get_db),
) -> list[RuleResponse]:
    return await rule_crud.list_all(db, patient_id=patient_id)


@router.post("", response_model=RuleResponse, status_code=status.HTTP_201_CREATED)
async def create_rule(
    payload: RuleCreateRequest,
    current_user: StaffUser = Depends(_DOCTOR_OR_ADMIN),
    db: AsyncSession = Depends(get_db),
) -> RuleResponse:
    rule = await rule_crud.create_rule(
        db,
        name=payload.name,
        field=payload.field,
        operator=payload.operator,
        value=payload.value,
        action=payload.action,
        compare_mode=payload.compare_mode,
        condition_scope=payload.condition_scope,
        patient_id=payload.patient_id,
        created_by=current_user.id,
    )
    await write_audit_log(
        db,
        actor_id=current_user.id,
        action="rule_created",
        entity_type="rule",
        entity_id=str(rule.id),
    )
    return rule
