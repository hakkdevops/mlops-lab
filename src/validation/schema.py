import hashlib
import json
import re
from datetime import date, datetime, timezone
from math import isfinite
from typing import Any

CLAIM_ID_PATTERN = re.compile(r"^CLAIM-\d{6}$")
EMAIL_PATTERN = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
PHONE_PATTERN = re.compile(r"(?:\+?\d[\d ()-]{7,}\d)")
VIN_PATTERN = re.compile(r"\b[A-HJ-NPR-Z0-9]{17}\b", re.IGNORECASE)
PERSONAL_FIELD_NAMES = {
    "address",
    "claimant_name",
    "customer_name",
    "email",
    "employee_name",
    "phone",
    "phone_number",
    "vin",
}

SCHEMA_VERSION = "1.0"

ALLOWED_FIELDS = {
    "claim_id",
    "vehicle_model",
    "model_year",
    "claim_date",
    "fault_category",
    "description",
    "labor_hours",
    "resolution",
}

ALLOWED_FAULT_CATEGORIES = {
    "engine",
    "transmission",
    "electrical",
    "brakes",
    "body",
    "other",
}


def _add_error(
    errors: list[dict[str, str]],
    code: str,
    field: str,
    message: str,
) -> None:
    errors.append({"code": code, "field": field, "message": message})


def validate_record(
    record: dict[str, Any],
    source_object_name: str = "unknown",
    ingestion_timestamp: str | None = None,
    reference_date: date | None = None,
) -> dict[str, Any]:
    timestamp = ingestion_timestamp
    if timestamp is None:
        timestamp = (
            datetime.now(timezone.utc)
            .isoformat(timespec="microseconds")
            .replace("+00:00", "Z")
        )

    canonical_record = json.dumps(
        record,
        sort_keys=True,
        separators=(",", ":"),
    )
    source_checksum = hashlib.sha256(
        canonical_record.encode("utf-8")
    ).hexdigest()

    lineage = {
        "schema_version": SCHEMA_VERSION,
        "source_object_name": source_object_name,
        "ingestion_timestamp": timestamp,
        "source_checksum": source_checksum,
    }

    errors: list[dict[str, str]] = []
    validation_date = reference_date or date.today()

    for field in sorted(ALLOWED_FIELDS):
        if field not in record:
            _add_error(
                errors,
                "missing_required_field",
                field,
                f"{field} is required",
            )

    for field in record:
        if field not in ALLOWED_FIELDS:
            _add_error(
                errors,
                "unknown_field",
                field,
                f"{field} is not allowed",
            )
        if field.lower() in PERSONAL_FIELD_NAMES:
            _add_error(
                errors,
                "personal_data_not_allowed",
                field,
                f"{field} may contain personal data",
            )

    claim_id = record.get("claim_id")
    if "claim_id" in record and (
        not isinstance(claim_id, str)
        or CLAIM_ID_PATTERN.fullmatch(claim_id) is None
    ):
        _add_error(
            errors,
            "invalid_claim_id",
            "claim_id",
            "claim_id must match CLAIM-000001",
        )

    model_year = record.get("model_year")
    if "model_year" in record and (
        type(model_year) is not int
        or not 2000 <= model_year <= 2100
    ):
        _add_error(
            errors,
            "invalid_model_year",
            "model_year",
            "model_year must be an integer between 2000 and 2100",
        )

    claim_date = record.get("claim_date")
    if "claim_date" in record:
        if not isinstance(claim_date, str):
            _add_error(
                errors,
                "invalid_claim_date",
                "claim_date",
                "claim_date must use ISO format YYYY-MM-DD",
            )
        else:
            try:
                parsed_claim_date = date.fromisoformat(claim_date)
            except ValueError:
                _add_error(
                    errors,
                    "invalid_claim_date",
                    "claim_date",
                    "claim_date must use ISO format YYYY-MM-DD",
                )
            else:
                if parsed_claim_date > validation_date:
                    _add_error(
                        errors,
                        "future_claim_date",
                        "claim_date",
                        "claim_date cannot be in the future",
                    )

    fault_category = record.get("fault_category")
    if "fault_category" in record and (
        not isinstance(fault_category, str)
        or fault_category not in ALLOWED_FAULT_CATEGORIES
    ):
        _add_error(
            errors,
            "invalid_fault_category",
            "fault_category",
            "fault_category is not supported",
        )

    labor_hours = record.get("labor_hours")
    if "labor_hours" in record and (
        type(labor_hours) not in (int, float)
        or not isfinite(labor_hours)
        or not 0 <= labor_hours <= 100
    ):
        _add_error(
            errors,
            "invalid_labor_hours",
            "labor_hours",
            "labor_hours must be a finite number between 0 and 100",
        )

    for field, maximum_length in (
        ("vehicle_model", 80),
        ("description", 1000),
        ("resolution", 1000),
    ):
        if field not in record:
            continue

        value = record[field]
        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value) > maximum_length
        ):
            _add_error(
                errors,
                f"invalid_{field}",
                field,
                f"{field} must be nonblank and at most {maximum_length} characters",
            )

    for field in ("description", "resolution", "vehicle_model"):
        value = record.get(field)
        if not isinstance(value, str):
            continue
        if (
            VIN_PATTERN.search(value)
            or EMAIL_PATTERN.search(value)
            or PHONE_PATTERN.search(value)
        ):
            _add_error(
                errors,
                "personal_data_not_allowed",
                field,
                f"{field} appears to contain personal data",
            )

    return {
        "valid": not errors,
        "errors": errors,
        "record": record if not errors else None,
        "lineage": lineage,
    }


def validate_batch(
    records: list[dict[str, Any]],
    source_object_name: str = "unknown",
    ingestion_timestamp: str | None = None,
    reference_date: date | None = None,
) -> list[dict[str, Any]]:
    timestamp = ingestion_timestamp or (
        datetime.now(timezone.utc)
        .isoformat(timespec="microseconds")
        .replace("+00:00", "Z")
    )
    seen_claim_ids: set[str] = set()
    results: list[dict[str, Any]] = []

    for record in records:
        result = validate_record(
            record,
            source_object_name=source_object_name,
            ingestion_timestamp=timestamp,
            reference_date=reference_date,
        )
        claim_id = record.get("claim_id")
        if isinstance(claim_id, str) and claim_id in seen_claim_ids:
            result["errors"].append(
                {
                    "code": "duplicate_claim_id",
                    "field": "claim_id",
                    "message": f"{claim_id} appears more than once in this batch",
                }
            )
            result["valid"] = False
            result["record"] = None
        elif isinstance(claim_id, str):
            seen_claim_ids.add(claim_id)

        results.append(result)

    return results