import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.patient import Patient
from app.schemas.patient import PatientCreateRequest


async def create_patient(
    db: AsyncSession, *, data: PatientCreateRequest, created_by: uuid.UUID
) -> Patient:
    now = datetime.now(timezone.utc)
    patient = Patient(
        full_name=data.full_name,
        contact=data.contact,
        language=data.language,
        condition=data.condition,
        consent_given=data.consent_given,
        consent_recorded_at=now if data.consent_given else None,
        consent_recorded_by=created_by if data.consent_given else None,
        created_by=created_by,
    )
    db.add(patient)
    await db.commit()
    await db.refresh(patient)
    return patient


async def get_by_id(db: AsyncSession, patient_id: uuid.UUID) -> Patient | None:
    return await db.get(Patient, patient_id)


async def list_patients(db: AsyncSession) -> list[Patient]:
    result = await db.execute(select(Patient).order_by(Patient.created_at.desc()))
    return list(result.scalars().all())
