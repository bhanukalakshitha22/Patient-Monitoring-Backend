import logging
import uuid

from app.db.models.report import ExtractionStatus, ReportSource, ReportType
from app.db.session import AsyncSessionLocal
from app.services.crud import report as report_crud
from app.services.extraction import gemini_client
from app.services.followup import comparison as followup_comparison
from app.services.extraction.report_types import (
    CONFIDENCE_THRESHOLD,
    EXTRACTION_SCHEMAS,
    ClassificationResult,
)
from app.services.storage.local import LocalDiskStorage

logger = logging.getLogger(__name__)

CLASSIFY_PROMPT = (
    "You are looking at a medical report. Classify it into exactly one of: "
    "discharge_summary, prescription, blood_report, scan, unknown. "
    "Use 'unknown' if it does not clearly match one of the other types or the "
    "document is unreadable. Return your confidence (0 to 1) in this classification."
)

EXTRACT_PROMPT_TEMPLATE = (
    "You are extracting structured data from a medical report of type '{report_type}'. "
    "Only extract fields that are explicitly present in the document. "
    "If a field is not present, leave it null (or an empty list for list fields) — "
    "never guess, infer, or fill in a plausible-sounding value."
)


async def run(report_id: uuid.UUID) -> None:
    """Classify + extract a report's fields via Gemini, then persist the result.

    Designed to run as a FastAPI BackgroundTask, so it opens its own DB session
    rather than reusing the request-scoped one.
    """
    storage = LocalDiskStorage()

    async with AsyncSessionLocal() as db:
        report = await report_crud.get_by_id(db, report_id)
        if report is None:
            logger.warning("extraction pipeline: report %s not found", report_id)
            return

        try:
            file_bytes = await storage.read(report.storage_path)

            classification = await gemini_client.generate_structured(
                file_bytes=file_bytes,
                mime_type=report.mime_type,
                prompt=CLASSIFY_PROMPT,
                response_schema=ClassificationResult,
            )
            assert isinstance(classification, ClassificationResult)

            if classification.report_type == ReportType.UNKNOWN:
                # Guardrail: this isn't any kind of recognized medical report at all
                # (e.g. a random photo). For a patient upload, reject outright instead
                # of queuing it for nurse review — there's nothing clinical to review.
                # A staff upload keeps the old behavior (nurse reviews/reclassifies).
                if report.source == ReportSource.PATIENT:
                    report = await report_crud.update_extraction_result(
                        db,
                        report=report,
                        report_type=classification.report_type,
                        extraction_status=ExtractionStatus.REJECTED,
                        raw_extraction=None,
                    )
                    await followup_comparison.handle_rejected(db, report)
                else:
                    await report_crud.update_extraction_result(
                        db,
                        report=report,
                        report_type=classification.report_type,
                        extraction_status=ExtractionStatus.NEEDS_REVIEW,
                        raw_extraction=None,
                    )
                return

            if classification.confidence < CONFIDENCE_THRESHOLD:
                # A recognized report type, just not confidently readable — still a
                # legitimate document, so route to nurse review rather than rejecting.
                report = await report_crud.update_extraction_result(
                    db,
                    report=report,
                    report_type=classification.report_type,
                    extraction_status=ExtractionStatus.NEEDS_REVIEW,
                    raw_extraction=None,
                )
                if report.source == ReportSource.PATIENT:
                    await followup_comparison.handle_unreadable(
                        db, report, "report type could not be confidently classified"
                    )
                return

            schema = EXTRACTION_SCHEMAS[classification.report_type]
            extraction = await gemini_client.generate_structured(
                file_bytes=file_bytes,
                mime_type=report.mime_type,
                prompt=EXTRACT_PROMPT_TEMPLATE.format(report_type=classification.report_type.value),
                response_schema=schema,
            )

            report = await report_crud.update_extraction_result(
                db,
                report=report,
                report_type=classification.report_type,
                extraction_status=ExtractionStatus.EXTRACTED,
                raw_extraction=extraction.model_dump(mode="json"),
            )
            if report.source == ReportSource.PATIENT:
                await followup_comparison.run(db, report)
        except Exception:
            logger.exception("extraction pipeline failed for report %s", report_id)
            report = await report_crud.update_extraction_result(
                db,
                report=report,
                report_type=report.report_type,
                extraction_status=ExtractionStatus.FAILED,
                raw_extraction=None,
            )
            if report.source == ReportSource.PATIENT:
                await followup_comparison.handle_unreadable(db, report, "extraction failed")
