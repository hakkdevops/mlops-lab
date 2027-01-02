# Stage 3 exercise: warranty data contract

This exercise implements the Stage 3 goal from the
[Warranty AI MLOps Platform Lab](warranty_ai_mlops_platform_lab.md): define a
versioned contract for synthetic warranty records before building the
ingestion pipeline.

For a slower lesson-by-lesson introduction to writing pytest tests, use the
[Stage 3 Python testing practice guide](stage-3-python-testing-practice.md).
Type the examples yourself and stop after each lesson.

Work from one feature branch. The learner should run commands, inspect the
changes, and explain each checkpoint. The coding agent should make small,
reviewable edits and stop at each `[CHECKPOINT]` rather than completing the
stage in one pass.

## Exercise outcome

At the end, the repository should contain:

```text
src/
  validation/
    __init__.py
    schema.py
tests/
  fixtures/
    valid_warranty_claim.json
    invalid_warranty_claim.json
    duplicate_warranty_claim.json
  test_validation.py
docs/
  stage-3-data-contract-exercise.md
```

The result must:

- Use schema version `1.0`.
- Accept a valid synthetic warranty record.
- Reject missing fields, invalid types, invalid dates, unsupported categories,
  negative labor hours, and personal identifiers.
- Detect duplicate `claim_id` values within one exercise batch.
- Attach the same lineage fields to every validation output.
- Pass focused `pytest` tests.
- Contain no real customer, employee, VIN, phone, address, or claim data.

Stage 3 defines and tests the contract. Do not add AWS permissions, S3 uploads,
model training, or a complete ingestion pipeline yet.

## How to work with the agent

Use these roles during the exercise:

| Role | Learner | Coding agent |
| --- | --- | --- |
| Decisions | Approves field rules and boundary values | Proposes small, documented choices |
| Inspection | Reads every change and explains its purpose | Points to exact files and relevant lines |
| Implementation | Runs commands and tests | Edits the repository after approval |
| Evidence | Verifies output and records results | Reports checks honestly; never claims unrun tests passed |
| Scope | Confirms the checkpoint before continuing | Stops at each checkpoint |

Useful prompts:

```text
Show me the next Stage 3 checkpoint and explain what I will learn.
```

```text
Make only the changes for the current checkpoint, then stop.
```

```text
Explain this field rule and show a test that proves it.
```

```text
Review my current diff without editing anything.
```

## Prerequisites

1. Use the repository root:

   ```bash
   cd /mnt/c/Users/hakki/projectl/intelligentSoftwarefactory/mlops
   ```

2. Confirm that `main` is synchronized and the working tree is clean:

   ```bash
   git switch main
   git pull --ff-only
   git status --short --branch
   ```

3. Create the exercise branch:

   ```bash
   git switch -c exercise/stage-3-data-contract
   ```

4. Confirm Python is available:

   ```bash
   python3 --version
   ```

5. Create and activate an isolated environment:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -U pip
   ```

6. Install only the test runner for this stage:

   ```bash
   python -m pip install pytest
   ```

[CHECKPOINT] The prompt should show `(.venv)`, `git status` should show the
feature branch, and no application files have been created yet.

## Contract decisions

Use these field definitions for version `1.0`.

| Field | Type | Rule | Example |
| --- | --- | --- | --- |
| `claim_id` | string | Required; format `CLAIM-` plus six digits | `CLAIM-000001` |
| `vehicle_model` | string | Required; 1-80 nonblank characters | `Demo Sedan 2.0` |
| `model_year` | integer | Required; 2000-2100 | `2023` |
| `claim_date` | string | Required; ISO date `YYYY-MM-DD` and not in the future | `2026-10-15` |
| `fault_category` | string | One allowed category | `engine` |
| `description` | string | Required; 1-1000 characters; synthetic content only | `Synthetic intermittent noise report` |
| `labor_hours` | number | Required; 0-100 inclusive | `1.5` |
| `resolution` | string | Required; 1-1000 characters | `Synthetic inspection and repair` |

Allowed `fault_category` values for version `1.0`:

```text
engine
transmission
electrical
brakes
body
other
```

The first version should reject unknown fields. This prevents misspelled
properties from being silently ignored.

### Personal-data policy

Reject records when a key name or value appears to contain a real identifier,
including:

- `vin`
- customer, employee, or claimant names
- phone numbers
- street addresses
- email addresses

Synthetic fixtures must not include these fields. Stage 3 may start with a
documented pattern check; stronger production detection belongs to a later
privacy and data-quality stage.

## Step 1: Create the Python package skeleton

Ask the agent to create:

```bash
mkdir -p src/validation tests/fixtures
touch src/validation/__init__.py
```

Use PowerShell instead of `mkdir` and `touch` when working outside WSL.

Ask the agent to explain why `__init__.py` is present and how the tests will
import validation code.

Verify:

```bash
find src tests -maxdepth 3 -type f -print
git status --short
```

[CHECKPOINT] Stop before writing the schema. Confirm the expected empty
directories and package file exist.

## Step 2: Define the schema metadata and error shape

Open a learner/agent discussion before implementation:

```text
Should each validation failure contain one message per bad field or a single
combined message?
```

Use this consistent shape:

```python
{
    "valid": True,
    "errors": [],
    "record": {...},
    "lineage": {...},
}
```

For invalid output:

```python
{
    "valid": False,
    "errors": [
        {
            "code": "invalid_model_year",
            "field": "model_year",
            "message": "model_year must be between 2000 and 2100",
        }
    ],
    "record": None,
    "lineage": {...},
}
```

Schema metadata:

```python
SCHEMA_VERSION = "1.0"
ALLOWED_FAULT_CATEGORIES = {
    "engine",
    "transmission",
    "electrical",
    "brakes",
    "body",
    "other",
}
```

[CHECKPOINT] Learner and agent agree on stable error codes, required fields,
and allowed fields. Do not add validation logic yet.

## Step 3: Add synthetic fixtures

Add three JSON fixtures:

### Valid record

```json
{
  "claim_id": "CLAIM-000001",
  "vehicle_model": "Demo Sedan 2.0",
  "model_year": 2023,
  "claim_date": "2026-10-15",
  "fault_category": "electrical",
  "description": "Synthetic intermittent sensor warning during laboratory testing.",
  "labor_hours": 1.5,
  "resolution": "Synthetic sensor replacement and verification."
}
```

### Invalid record

Deliberately use:

- `CLAIM-invalid` instead of the required ID format.
- A future date.
- `-1` labor hours.
- An unknown fault category.

### Duplicate record

Copy the valid record and use the same `claim_id`. A duplicate can otherwise
use different descriptive values; the duplicate rule is based on `claim_id`.

Use only synthetic text. Do not copy real warranty cases.

[CHECKPOINT] Validate the JSON syntax:

```bash
python -m json.tool tests/fixtures/valid_warranty_claim.json
python -m json.tool tests/fixtures/invalid_warranty_claim.json
python -m json.tool tests/fixtures/duplicate_warranty_claim.json
```

## Step 4: Write failing tests first

Write focused tests before implementation:

1. A valid record returns `valid=True`.
2. Every required field is checked.
3. Unknown fields are rejected.
4. `claim_id` follows `CLAIM-000001`.
5. `model_year` is an integer within range.
6. `claim_date` is an ISO date and not in the future.
7. `fault_category` is allow-listed.
8. `labor_hours` is numeric and within range.
9. A suspicious personal-data field is rejected.
10. Duplicate IDs return a `duplicate_claim_id` error.
11. Valid and invalid outputs include the same lineage fields.

Run:

```bash
python -m pytest -q
```

The first run is expected to fail because `src/validation/schema.py` does not
exist or is incomplete. That is useful test-first evidence; do not treat it as
a successful checkpoint.

[CHECKPOINT] Review the failure messages. Confirm that each failure describes a
contract behavior rather than a typo or broken import.

## Step 5: Implement validation

Create `src/validation/schema.py`.

Implement small functions:

```python
def validate_record(record: dict) -> dict:
    ...


def validate_batch(records: list[dict]) -> list[dict]:
    ...
```

Do not begin with one large function. Suggested internal functions:

- `validate_required_fields`
- `validate_unknown_fields`
- `validate_field_types`
- `validate_field_values`
- `validate_privacy`
- `build_lineage`

Every result should include:

```text
schema_version
ingestion_timestamp
source_object_name
source_checksum
```

For this local exercise:

- Supply `source_object_name` as an argument to validation.
- Compute `source_checksum` from the canonical JSON representation.
- Generate `ingestion_timestamp` in UTC with a `Z` suffix.
- Do not invent an AWS object key or ARN.

Run:

```bash
python -m pytest -q
```

[CHECKPOINT] All Stage 3 tests pass. If they do not, fix one failure at a time
and rerun the focused test before the whole suite.

Useful focused commands:

```bash
python -m pytest tests/test_validation.py::test_valid_record -q
python -m pytest tests/test_validation.py::test_duplicate_record -q
```

## Step 6: Review boundary cases

Ask the agent to explain and test these boundaries:

- Model year `1999`, `2000`, `2100`, and `2101`.
- Labor hours `-0.1`, `0`, `100`, and `100.1`.
- Empty and whitespace-only text.
- Boolean values, because Python treats `True` as an integer subclass.
- A duplicate in the same batch and the same record in separate batches.
- A date equal to today and one day after today.

Do not use the current date as an unchanging fixture; inject a reference date
or freeze time so tests remain reproducible.

[CHECKPOINT] Tests demonstrate the chosen boundaries instead of only checking
the examples.

## Step 7: Document and review the contract

Add short developer instructions to the package or test directory explaining:

- Schema version.
- Allowed fields and categories.
- How error codes are consumed.
- How lineage is generated.
- The fact that schema changes require a version decision.
- Which privacy controls are deliberately deferred.

Review:

```bash
git diff --check
git diff --stat
git diff
```

Then run the final verification:

```bash
python -m pytest -q
python -m compileall -q src tests
```

[CHECKPOINT] The learner can explain each test and no test relies on network
access, AWS credentials, real warranty data, or a fixed wall-clock timestamp.

## Step 8: Create evidence and a pull request

Record evidence in the PR description:

```text
Validation performed:
- python -m pytest -q: [result]
- python -m compileall -q src tests: [result]
- synthetic fixtures reviewed: yes
- AWS calls performed by Stage 3: none

Limitations:
- pattern-based privacy checks are not a complete PII detector
- no records have been uploaded to AWS
```

Commit:

```bash
git add src tests docs
git commit -m "Add versioned warranty data contract"
git push -u origin exercise/stage-3-data-contract
```

Create the PR:

```bash
gh pr create \
  --base main \
  --head exercise/stage-3-data-contract \
  --title "Add versioned warranty data contract" \
  --body "Add the Stage 3 schema, synthetic fixtures, validation rules, lineage metadata, duplicate checks, and focused tests."
```

Confirm checks:

```bash
gh pr checks --watch
```

## Completion checklist

Mark the following only when evidence exists:

- [ ] Schema version is explicit and covered by a test.
- [ ] Validation rules are implemented and tested.
- [ ] Valid, invalid, and duplicate fixtures use synthetic data.
- [ ] Unknown fields and personal-data field names are rejected.
- [ ] Date and numeric boundaries are tested.
- [ ] Every valid and invalid output contains lineage metadata.
- [ ] Tests pass without AWS or network access.
- [ ] The PR contains commands and verified results.

After the PR is merged, update the Stage 3 completion evidence in the
[main lab guide](warranty_ai_mlops_platform_lab.md), then continue to Stage 4:
build the first Python ingestion pipeline.

## Troubleshooting

### Import errors

Run from the repository root and confirm that `src/validation/__init__.py`
exists. Prefer a package import configured by the project rather than changing
Python's import path inside tests.

### Tests pass independently but fail together

Check for shared state, especially a module-level duplicate-ID set or a
hard-coded clock. Batch validation state must be reset for each call.

### Date tests change over time

Inject a reference date into validation. Tests should not depend on the date
when the suite happens to run.

### A privacy value is missed

Record the missed pattern as a test failure, then implement the smallest
documented rule. Do not claim complete PII detection. Later stages may require
a dedicated service and human-reviewed controls.

### Python command differs on the platform

Use the interpreter command available in the active environment. Once `.venv`
is activated, `python` should refer to that environment on both WSL and
PowerShell.
