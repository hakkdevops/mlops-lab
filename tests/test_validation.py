import hashlib
import json
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from src.validation.schema import validate_batch, validate_record

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> dict:
    with (FIXTURES / name).open(encoding="utf-8") as fixture:
        return json.load(fixture)


def test_valid_record_is_accepted() -> None:
    result = validate_record(load_fixture("valid_warranty_claim.json"))

    assert result["valid"] is True
    assert result["errors"] == []
    assert result["record"] == load_fixture("valid_warranty_claim.json")


def test_valid_record_has_lineage() -> None:
    record = load_fixture("valid_warranty_claim.json")
    canonical_record = json.dumps(
        record,
        sort_keys=True,
        separators=(",", ":"),
    )
    expected_checksum = hashlib.sha256(
        canonical_record.encode("utf-8")
    ).hexdigest()

    result = validate_record(
        record,
        source_object_name="fixtures/valid_warranty_claim.json",
        ingestion_timestamp="2024-06-06T12:00:00Z",
    )

    assert result["lineage"] == {
        "schema_version": "1.0",
        "source_object_name": "fixtures/valid_warranty_claim.json",
        "ingestion_timestamp": "2024-06-06T12:00:00Z",
        "source_checksum": expected_checksum,
    }


def test_valid_record_generates_ingestion_timestamp() -> None:
    before = datetime.now(timezone.utc)
    result = validate_record(
        load_fixture("valid_warranty_claim.json"),
        source_object_name="fixtures/valid_warranty_claim.json",
    )
    after = datetime.now(timezone.utc)

    generated = datetime.fromisoformat(
        result["lineage"]["ingestion_timestamp"].replace("Z", "+00:00")
    )

    assert generated.tzinfo == timezone.utc
    assert before <= generated <= after


def test_invalid_record_is_rejected() -> None:
    result = validate_record(
        load_fixture("invalid_warranty_claim.json"),
        reference_date=date(2026, 12, 31),
    )

    assert result["valid"] is False

    codes = {error["code"] for error in result["errors"]}
    assert codes == {
        "invalid_claim_id",
        "future_claim_date",
        "invalid_fault_category",
        "invalid_labor_hours",
    }

@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (1999, False),
        (2000, True),
        (2100, True),
        (2101, False),
    ],
)
def test_model_year_boundaries(value: int, expected: bool) -> None:
    record = load_fixture("valid_warranty_claim.json")
    record["model_year"] = value
    result = validate_record(record)

    assert result["valid"] is expected


def test_missing_required_field_is_rejected() -> None:
    record = load_fixture("valid_warranty_claim.json")
    del record["resolution"]

    result = validate_record(record)

    assert result["valid"] is False
    assert "missing_required_field" in {
        error["code"] for error in result["errors"]
    }


def test_unknown_field_is_rejected() -> None:
    record = load_fixture("valid_warranty_claim.json")
    record["unknown_field"] = "unexpected"

    result = validate_record(record)

    assert result["valid"] is False
    assert "unknown_field" in {error["field"] for error in result["errors"]}
    assert "unknown_field" in {
        error["code"]
        for error in result["errors"]
        if error["field"] == "unknown_field"
    }


@pytest.mark.parametrize(
    "claim_id",
    ["CLAIM-invalid", "CLAIM-00001", "claim-000001", 123456, None],
)
def test_invalid_claim_id_is_rejected(claim_id: object) -> None:
    record = load_fixture("valid_warranty_claim.json")
    record["claim_id"] = claim_id

    result = validate_record(record)

    assert result["valid"] is False
    assert "invalid_claim_id" in {error["code"] for error in result["errors"]}


@pytest.mark.parametrize("model_year", ["2023", True, None])
def test_model_year_type_is_rejected(model_year: object) -> None:
    record = load_fixture("valid_warranty_claim.json")
    record["model_year"] = model_year

    result = validate_record(record)

    assert result["valid"] is False
    assert "invalid_model_year" in {
        error["code"] for error in result["errors"]
    }


@pytest.mark.parametrize(
    "claim_date",
    ["not-a-date", "2026-99-01", 20261015, None],
)
def test_invalid_claim_date_is_rejected(claim_date: object) -> None:
    record = load_fixture("valid_warranty_claim.json")
    record["claim_date"] = claim_date

    result = validate_record(record)

    assert result["valid"] is False
    assert "invalid_claim_date" in {
        error["code"] for error in result["errors"]
    }


def test_future_claim_date_is_rejected() -> None:
    record = load_fixture("valid_warranty_claim.json")
    record["claim_date"] = "2026-01-03"

    result = validate_record(record, reference_date=date(2026, 1, 2))

    assert result["valid"] is False
    assert "future_claim_date" in {
        error["code"] for error in result["errors"]
    }


@pytest.mark.parametrize(
    "fault_category",
    ["unknown", "Engine", "", None],
)
def test_invalid_fault_category_is_rejected(fault_category: object) -> None:
    record = load_fixture("valid_warranty_claim.json")
    record["fault_category"] = fault_category

    result = validate_record(record)

    assert result["valid"] is False
    assert "invalid_fault_category" in {
        error["code"] for error in result["errors"]
    }


@pytest.mark.parametrize(
    ("labor_hours", "expected"),
    [
        (-0.1, False),
        (0, True),
        (100, True),
        (100.1, False),
        (True, False),
    ],
)
def test_labor_hours_boundaries(
    labor_hours: object,
    expected: bool,
) -> None:
    record = load_fixture("valid_warranty_claim.json")
    record["labor_hours"] = labor_hours

    result = validate_record(record)

    assert result["valid"] is expected


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("vehicle_model", ""),
        ("vehicle_model", " " * 5),
        ("description", "x" * 1001),
        ("resolution", None),
    ],
)
def test_invalid_text_fields_are_rejected(field: str, value: object) -> None:
    record = load_fixture("valid_warranty_claim.json")
    record[field] = value

    result = validate_record(record)

    assert result["valid"] is False
    assert f"invalid_{field}" in {
        error["code"] for error in result["errors"]
    }


def test_personal_data_field_is_rejected() -> None:
    record = load_fixture("valid_warranty_claim.json")
    record["vin"] = "1M8GDM9AXKP042788"

    result = validate_record(record)

    assert result["valid"] is False
    assert "personal_data_not_allowed" in {
        error["code"] for error in result["errors"]
    }


@pytest.mark.parametrize(
    "description",
    [
        "Contact owner at demo@example.com",
        "Call 555-123-4567",
        "Vehicle 1M8GDM9AXKP042788",
    ],
)
def test_personal_data_values_are_rejected(description: str) -> None:
    record = load_fixture("valid_warranty_claim.json")
    record["description"] = description

    result = validate_record(record)

    assert result["valid"] is False
    assert "personal_data_not_allowed" in {
        error["code"] for error in result["errors"]
    }


def test_duplicate_claim_id_is_rejected_in_batch() -> None:
    valid = load_fixture("valid_warranty_claim.json")
    duplicate = load_fixture("duplicate_warranty_claim.json")

    results = validate_batch([valid, duplicate])

    assert results[0]["valid"] is True
    assert results[1]["valid"] is False
    assert "duplicate_claim_id" in {
        error["code"] for error in results[1]["errors"]
    }


def test_batch_results_share_ingestion_timestamp() -> None:
    valid = load_fixture("valid_warranty_claim.json")
    second = {**valid, "claim_id": "CLAIM-000002"}

    results = validate_batch(
        [valid, second],
        ingestion_timestamp="2026-12-31T12:00:00Z",
    )

    assert {
        result["lineage"]["ingestion_timestamp"] for result in results
    } == {"2026-12-31T12:00:00Z"}