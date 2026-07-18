from pydantic import BaseModel, Field

from app.db.models.report import ReportType

CONFIDENCE_THRESHOLD = 0.6


class ClassificationResult(BaseModel):
    report_type: ReportType
    confidence: float = Field(ge=0.0, le=1.0)


class Medication(BaseModel):
    name: str | None = None
    dosage: str | None = None
    frequency: str | None = None


class DischargeSummaryFields(BaseModel):
    diagnosis: str | None = None
    admission_date: str | None = None
    discharge_date: str | None = None
    medications: list[Medication] = Field(default_factory=list)
    follow_up_instructions: str | None = None
    condition_at_discharge: str | None = None
    surgery_notes: str | None = None
    treatment_given: str | None = None
    investigation_summary: str | None = None


class PrescriptionFields(BaseModel):
    medications: list[Medication] = Field(default_factory=list)
    prescribing_doctor: str | None = None
    date: str | None = None


class BloodTestResult(BaseModel):
    test_name: str | None = None
    value: str | None = None
    unit: str | None = None
    reference_range: str | None = None


class BloodReportFields(BaseModel):
    test_date: str | None = None
    results: list[BloodTestResult] = Field(default_factory=list)


class ScanFields(BaseModel):
    scan_type: str | None = None
    findings: str | None = None
    impression: str | None = None
    date: str | None = None


EXTRACTION_SCHEMAS: dict[ReportType, type[BaseModel]] = {
    ReportType.DISCHARGE_SUMMARY: DischargeSummaryFields,
    ReportType.PRESCRIPTION: PrescriptionFields,
    ReportType.BLOOD_REPORT: BloodReportFields,
    ReportType.SCAN: ScanFields,
}
