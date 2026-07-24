import re
from typing import Any

_NUMERIC_RE = re.compile(r"-?\d+(?:\.\d+)?")


def _parse_numeric(value: Any) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        match = _NUMERIC_RE.search(value)
        if match:
            try:
                return float(match.group())
            except ValueError:
                return None
    return None


def flatten_numeric_fields(data: dict[str, Any]) -> dict[str, float]:
    """Flatten an extracted report's fields into {field_name: numeric_value}.

    Handles two shapes found in services/extraction/report_types.py:
    - top-level scalar fields whose string value is (or contains) a number
    - list-of-dict fields shaped like BloodReportFields.results
      ({"test_name"/"name": ..., "value": ...}) — the list item's name becomes the
      flattened field name, e.g. "creatinine": 1.3

    Fields that don't parse as numeric (dates, free text, etc.) are silently skipped —
    comparison/threshold rules can only reference fields that made it into this dict.
    """
    flat: dict[str, float] = {}
    for key, value in data.items():
        if isinstance(value, list):
            for item in value:
                if not isinstance(item, dict):
                    continue
                name = item.get("test_name") or item.get("name")
                if not name:
                    continue
                parsed = _parse_numeric(item.get("value"))
                if parsed is not None:
                    # Gemini's OCR'd casing of a test name isn't something a rule author
                    # can control ("Creatinine" vs "creatinine") — normalize so rule.field
                    # matching (case-sensitive in evaluate_rule) still works.
                    flat[name.strip().lower()] = parsed
        else:
            parsed = _parse_numeric(value)
            if parsed is not None:
                flat[key.strip().lower()] = parsed
    return flat
