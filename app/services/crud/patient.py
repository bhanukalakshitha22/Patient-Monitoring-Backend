import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.patient import Patient
from app.schemas.patient import PatientCreateRequest, PatientUpdateRequest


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


async def update_patient(
    db: AsyncSession, *, patient: Patient, data: PatientUpdateRequest, updated_by: uuid.UUID
) -> Patient:
    patient.full_name = data.full_name
    patient.contact = data.contact
    patient.language = data.language
    patient.condition = data.condition

    # Consent is a point-in-time fact, not just a flag — re-stamp who/when whenever it
    # actually flips (either direction), leave it alone on a no-op edit.
    if data.consent_given != patient.consent_given:
        if data.consent_given:
            patient.consent_recorded_at = datetime.now(timezone.utc)
            patient.consent_recorded_by = updated_by
        else:
            patient.consent_recorded_at = None
            patient.consent_recorded_by = None
    patient.consent_given = data.consent_given

    await db.commit()
    await db.refresh(patient)
    return patient


async def list_patients(db: AsyncSession) -> list[Patient]:
    result = await db.execute(select(Patient).order_by(Patient.created_at.desc()))
    return list(result.scalars().all())
