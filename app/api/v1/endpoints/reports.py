import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_patient, require_role
from app.db.models.patient import Patient
from app.db.models.report import ExtractionStatus, ReportSource
from app.db.models.staff_user import StaffRole, StaffUser
from app.db.session import get_db
from app.schemas.report import ReportConfirmRequest, ReportResponse
from app.services import reports as report_ingest
from app.services.audit import write_audit_log
from app.services.crud import patient as patient_crud
from app.services.crud import report as report_crud
from app.services.extraction import pipeline as extraction_pipeline
from app.services.storage.local import LocalDiskStorage

router = APIRouter(tags=["reports"])

_NURSE_OR_ADMIN = require_role(StaffRole.NURSE, StaffRole.ADMIN)
# Doctors can view reports/comparisons for context, but only nurse/admin upload/confirm.
_ANY_STAFF_READ = require_role(StaffRole.NURSE, StaffRole.DOCTOR, StaffRole.ADMIN)


@router.post(
    "/patients/{patient_id}/reports",
    response_model=ReportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_report(
    patient_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    file: UploadFile,
    current_user: StaffUser = Depends(_NURSE_OR_ADMIN),
    db: AsyncSession = Depends(get_db),
) -> ReportResponse:
    patient = await patient_crud.get_by_id(db, patient_id)
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")

    report = await report_ingest.ingest_report(
        db,
        patient_id=patient_id,
        file=file,
        uploaded_by=current_user.id,
        source=ReportSource.STAFF,
    )
    background_tasks.add_task(extraction_pipeline.run, report.id)
    return report


@router.get("/patients/{patient_id}/reports", response_model=list[ReportResponse])
async def list_patient_reports(
    patient_id: uuid.UUID,
    current_user: StaffUser = Depends(_ANY_STAFF_READ),
    db: AsyncSession = Depends(get_db),
) -> list[ReportResponse]:
    patient = await patient_crud.get_by_id(db, patient_id)
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
    return await report_crud.list_for_patient(db, patient_id)


@router.get("/reports/{report_id}", response_model=ReportResponse)
async def get_report(
    report_id: uuid.UUID,
    current_user: StaffUser = Depends(_ANY_STAFF_READ),
    db: AsyncSession = Depends(get_db),
) -> ReportResponse:
    report = await report_crud.get_by_id(db, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    return report


@router.patch("/reports/{report_id}/confirm", response_model=ReportResponse)
async def confirm_report(
    report_id: uuid.UUID,
    payload: ReportConfirmRequest,
    current_user: StaffUser = Depends(_NURSE_OR_ADMIN),
    db: AsyncSession = Depends(get_db),
) -> ReportResponse:
    report = await report_crud.get_by_id(db, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    if report.extraction_status not in (ExtractionStatus.EXTRACTED, ExtractionStatus.NEEDS_REVIEW):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Report extraction has not finished yet; nothing to confirm.",
        )

    updated = await report_crud.confirm_report(
        db,
        report=report,
        confirmed_data=payload.confirmed_data,
        confirmed_by=current_user.id,
    )

    await write_audit_log(
        db,
        actor_id=current_user.id,
        action="report_confirmed",
        entity_type="report",
        entity_id=str(report.id),
    )

    return updated


@router.get("/reports/{report_id}/file")
async def download_report_file(
    report_id: uuid.UUID,
    current_user: StaffUser = Depends(_ANY_STAFF_READ),
    db: AsyncSession = Depends(get_db),
) -> Response:
    report = await report_crud.get_by_id(db, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    storage = LocalDiskStorage()
    data = await storage.read(report.storage_path)
    return Response(
        content=data,
        media_type=report.mime_type,
        headers={"Content-Disposition": f'attachment; filename="{report.original_filename}"'},
    )


@router.post(
    "/patient/conversations/{conversation_id}/reports",
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_conversation_report(
    conversation_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    file: UploadFile,
    patient: Patient = Depends(get_current_patient),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Patient uploads a follow-up report from inside an active chat (via the attach
    icon in PatientChatPage). Auth is the same conversation-scoped patient token used
    for messages — no separate upload link/token. The outcome (received / stable /
    needs-review copy, or a rejection notice) is posted back into this same
    conversation as a system message once the pipeline finishes; this endpoint only
    acknowledges receipt.
    """
    report = await report_ingest.ingest_report(
        db,
        patient_id=patient.id,
        file=file,
        uploaded_by=None,
        source=ReportSource.PATIENT,
        conversation_id=conversation_id,
    )
    background_tasks.add_task(extraction_pipeline.run, report.id)
    return {"status": "accepted", "report_id": str(report.id)}
