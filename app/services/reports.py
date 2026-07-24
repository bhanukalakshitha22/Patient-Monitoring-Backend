import uuid

import filetype
from fastapi import HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models.report import Report, ReportSource
from app.services.audit import write_audit_log
from app.services.crud import report as report_crud
from app.services.storage.local import LocalDiskStorage

ALLOWED_MIME_TYPES = {"application/pdf", "image/png", "image/jpeg"}


async def ingest_report(
    db: AsyncSession,
    *,
    patient_id: uuid.UUID,
    file: UploadFile,
    uploaded_by: uuid.UUID | None,
    source: ReportSource,
    conversation_id: uuid.UUID | None = None,
) -> Report:
    """Validate, encrypt-and-store, and persist an uploaded report.

    Shared by the nurse-facing upload endpoint and the patient follow-up upload
    endpoint — the only difference between the two call sites is who's on the other
    end of `uploaded_by`/`source`. Raises HTTPException on validation failure.
    """
    settings = get_settings()
    data = await file.read()

    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the {settings.max_upload_mb}MB upload limit",
        )

    kind = filetype.guess(data)
    detected_mime = kind.mime if kind else None
    if detected_mime not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Only PDF, PNG, and JPEG are accepted.",
        )

    storage = LocalDiskStorage()
    storage_path = await storage.save(file.filename or "report", data)

    report = await report_crud.create_report(
        db,
        patient_id=patient_id,
        uploaded_by=uploaded_by,
        original_filename=file.filename or "report",
        storage_path=storage_path,
        mime_type=detected_mime,
        size_bytes=len(data),
        source=source,
        conversation_id=conversation_id,
    )

    await write_audit_log(
        db,
        actor_id=uploaded_by,
        action="report_uploaded",
        entity_type="report",
        entity_id=str(report.id),
        metadata={"patient_id": str(patient_id), "mime_type": detected_mime, "source": source.value},
    )

    return report
