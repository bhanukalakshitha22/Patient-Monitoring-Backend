import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.report import ComparisonStatus, ExtractionStatus, Report, ReportSource, ReportType


async def create_report(
    db: AsyncSession,
    *,
    patient_id: uuid.UUID,
    uploaded_by: uuid.UUID | None,
    original_filename: str,
    storage_path: str,
    mime_type: str,
    size_bytes: int,
    source: ReportSource = ReportSource.STAFF,
    conversation_id: uuid.UUID | None = None,
) -> Report:
    report = Report(
        patient_id=patient_id,
        uploaded_by=uploaded_by,
        conversation_id=conversation_id,
        original_filename=original_filename,
        storage_path=storage_path,
        mime_type=mime_type,
        size_bytes=size_bytes,
        extraction_status=ExtractionStatus.PENDING,
        source=source,
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)
    return report


async def get_by_id(db: AsyncSession, report_id: uuid.UUID) -> Report | None:
    return await db.get(Report, report_id)


async def get_latest_for_patient(db: AsyncSession, patient_id: uuid.UUID) -> Report | None:
    result = await db.execute(
        select(Report).where(Report.patient_id == patient_id).order_by(Report.created_at.desc()).limit(1)
    )
    return result.scalars().first()


async def get_latest_by_type_for_patient(
    db: AsyncSession, patient_id: uuid.UUID, report_type: ReportType
) -> Report | None:
    result = await db.execute(
        select(Report)
        .where(Report.patient_id == patient_id, Report.report_type == report_type)
        .order_by(Report.created_at.desc())
        .limit(1)
    )
    return result.scalars().first()


async def list_for_patient(db: AsyncSession, patient_id: uuid.UUID) -> list[Report]:
    result = await db.execute(
        select(Report).where(Report.patient_id == patient_id).order_by(Report.created_at.desc())
    )
    return list(result.scalars().all())


async def get_latest_confirmed_for_patient(
    db: AsyncSession,
    *,
    patient_id: uuid.UUID,
    report_type: ReportType,
    exclude_report_id: uuid.UUID,
) -> Report | None:
    """Baseline for follow-up comparison: the most recent nurse-confirmed report of the
    same type. Only confirmed reports qualify — comparing against an unreviewed report
    would let unverified data drive a patient-facing decision."""
    result = await db.execute(
        select(Report)
        .where(
            Report.patient_id == patient_id,
            Report.report_type == report_type,
            Report.id != exclude_report_id,
            Report.confirmed_at.is_not(None),
        )
        .order_by(Report.confirmed_at.desc())
        .limit(1)
    )
    return result.scalars().first()


async def update_extraction_result(
    db: AsyncSession,
    *,
    report: Report,
    report_type: ReportType | None,
    extraction_status: ExtractionStatus,
    raw_extraction: dict[str, Any] | None,
) -> Report:
    report.report_type = report_type
    report.extraction_status = extraction_status
    report.raw_extraction = raw_extraction
    await db.commit()
    await db.refresh(report)
    return report


async def confirm_report(
    db: AsyncSession,
    *,
    report: Report,
    confirmed_data: dict[str, Any],
    confirmed_by: uuid.UUID,
) -> Report:
    report.confirmed_data = confirmed_data
    report.confirmed_by = confirmed_by
    report.confirmed_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(report)
    return report


async def set_comparison_result(
    db: AsyncSession,
    *,
    report: Report,
    comparison_status: ComparisonStatus | None,
    comparison_details: list[dict[str, Any]] | None,
    compared_against_report_id: uuid.UUID | None,
    patient_message: str,
) -> Report:
    report.comparison_status = comparison_status
    report.comparison_details = comparison_details
    report.compared_against_report_id = compared_against_report_id
    report.patient_message = patient_message
    await db.commit()
    await db.refresh(report)
    return report
