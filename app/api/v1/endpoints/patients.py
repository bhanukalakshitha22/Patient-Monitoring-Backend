import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.models.staff_user import StaffRole, StaffUser
from app.db.session import get_db
from app.schemas.patient import PatientCreateRequest, PatientResponse, PatientUpdateRequest
from app.services.audit import write_audit_log
from app.services.crud import patient as patient_crud

router = APIRouter(prefix="/patients", tags=["patients"])

_NURSE_OR_ADMIN = require_role(StaffRole.NURSE, StaffRole.ADMIN)
# Read-only: doctors need patient identity (name) to make sense of who a rule or bed
# request refers to, but creating/editing patient records stays nurse/admin only.
_ANY_STAFF_READ = require_role(StaffRole.NURSE, StaffRole.DOCTOR, StaffRole.ADMIN)


@router.post("", response_model=PatientResponse, status_code=status.HTTP_201_CREATED)
async def create_patient(
    payload: PatientCreateRequest,
    current_user: StaffUser = Depends(_NURSE_OR_ADMIN),
    db: AsyncSession = Depends(get_db),
) -> PatientResponse:
    patient = await patient_crud.create_patient(db, data=payload, created_by=current_user.id)
    await write_audit_log(
        db,
        actor_id=current_user.id,
        action="patient_created",
        entity_type="patient",
        entity_id=str(patient.id),
        metadata={"consent_given": patient.consent_given},
    )
    return patient


@router.get("", response_model=list[PatientResponse])
async def list_patients(
    current_user: StaffUser = Depends(_ANY_STAFF_READ),
    db: AsyncSession = Depends(get_db),
) -> list[PatientResponse]:
    return await patient_crud.list_patients(db)


@router.get("/{patient_id}", response_model=PatientResponse)
async def get_patient(
    patient_id: uuid.UUID,
    current_user: StaffUser = Depends(_ANY_STAFF_READ),
    db: AsyncSession = Depends(get_db),
) -> PatientResponse:
    patient = await patient_crud.get_by_id(db, patient_id)
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
    return patient


@router.patch("/{patient_id}", response_model=PatientResponse)
async def update_patient(
    patient_id: uuid.UUID,
    payload: PatientUpdateRequest,
    current_user: StaffUser = Depends(_NURSE_OR_ADMIN),
    db: AsyncSession = Depends(get_db),
) -> PatientResponse:
    patient = await patient_crud.get_by_id(db, patient_id)
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
    patient = await patient_crud.update_patient(
        db, patient=patient, data=payload, updated_by=current_user.id
    )
    await write_audit_log(
        db,
        actor_id=current_user.id,
        action="patient_updated",
        entity_type="patient",
        entity_id=str(patient.id),
        metadata={"consent_given": patient.consent_given},
    )
    return patient
