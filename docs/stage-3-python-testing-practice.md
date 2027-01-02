# Stage 3 Python testing practice

This is a beginner guide for writing the Stage 3 tests yourself. The coding
agent should give one small step at a time, explain each line, and wait for the
learner to write and run it before continuing.

Use this guide with the
[Stage 3 data-contract exercise](stage-3-data-contract-exercise.md).

## Learning goal

By the end, you should understand how to:

- Import Python modules.
- Read JSON fixtures.
- Write a test function.
- Use `assert`.
- Run one test and then the whole test file.
- Read a failing result.
- Test one behavior without depending on unrelated behavior.

Do not begin with all tests at once. Write one small test, run it, understand
the result, and then add the next test.

## Practice rules

1. The learner types the code.
2. The agent explains one block of no more than about ten lines.
3. Run the test after every block.
4. Do not copy the complete final test file at the start.
5. A failing test is expected until the production function exists.
6. Fix one failure at a time.
7. Do not modify application code just to hide a failing test.

## Test vocabulary

| Term | Meaning |
| --- | --- |
| Test | A Python function that checks one expected behavior |
| Fixture | Sample input data stored outside the test |
| Assertion | A statement that stops the test if reality differs from expectation |
| Test runner | A tool that discovers and executes tests; here, `pytest` |
| Failure | The assertion result was different from the expected result |
| Error | The test could not run, often because of an import or syntax problem |

## Checkpoint 0: Confirm the test environment

Run:

```bash
source .venv/bin/activate
python --version
python -m pytest --version
```

Expected:

- The prompt includes `(.venv)`.
- Python and `pytest` versions are printed.

## Lesson 1: Create the test file

Create:

```text
tests/test_validation.py
```

Start with one line:

```python
import json
```

Meaning:

- `import` makes another module available.
- `json` is Python's built-in module for reading and writing JSON.
- The test file uses it to load a fixture.

Run:

```bash
python -m pytest tests/test_validation.py -q
```

At this point pytest reports:

```text
no tests ran
```

That result is expected because the file does not contain a test function.

Stop here and explain `import json` in your own words before continuing.

## Lesson 2: Import `Path`

Add:

```python
from pathlib import Path
```

Meaning:

- `from module import name` imports one named object.
- `Path` represents a filesystem path.
- Unlike string concatenation, `Path` handles directory separators safely.

The file should now contain:

```python
import json
from pathlib import Path
```

Run:

```bash
python -m pytest tests/test_validation.py -q
```

The file still has no tests, so `no tests ran` is expected.

## Lesson 3: Find the fixtures directory

Add:

```python
FIXTURES = Path(__file__).parent / "fixtures"
```

Read it from right to left:

1. `__file__` is the path of the current test file.
2. `Path(__file__)` converts it to a `Path` object.
3. `.parent` means the directory containing the file: `tests/`.
4. `/ "fixtures"` joins `fixtures` to that directory.

The result is the directory:

```text
tests/fixtures
```

This is better than a hard-coded absolute path because it works in VS Code,
WSL, GitHub Actions, and another checkout.

Stop and print the value if you want to inspect it:

```python
print(FIXTURES)
```

Do not leave debugging `print` statements in the final test.

## Lesson 4: Write a fixture loader

Add:

```python
def load_fixture(name: str) -> dict:
    with (FIXTURES / name).open(encoding="utf-8") as fixture:
        return json.load(fixture)
```

Explain each line:

1. `def` defines a Python function.
2. `name: str` says the expected argument is a string.
3. `-> dict` says the function returns a dictionary.
4. `FIXTURES / name` creates the complete filename.
5. `.open(...)` opens the file as text using UTF-8.
6. `with` closes the file automatically, including after an exception.
7. `json.load(...)` converts JSON text into Python values.
8. `return` gives the loaded dictionary to the caller.

Run:

```bash
python -m compileall -q tests/test_validation.py
```

This checks Python syntax only. It does not execute test behavior.

## Lesson 5: Write the first test

Create a test function:

```python
def test_valid_record_is_accepted() -> None:
    from src.validation.schema import validate_record

    result = validate_record(load_fixture("valid_warranty_claim.json"))

    assert result["valid"] is True
```

Important details:

- Pytest discovers functions whose names begin with `test_`.
- `-> None` means the test returns no useful value.
- The import is inside the function for this checkpoint so the failure first
  points to the missing production function.
- `result[...]` reads one key from the result dictionary.
- `assert` fails the test when the expression is false.
- `is True` checks that the value is exactly the Boolean `True`.

Run only this test:

```bash
python -m pytest tests/test_validation.py::test_valid_record_is_accepted -q
```

Expected result:

```text
ImportError: cannot import name 'validate_record'
```

This is useful. The test states the desired public function before production
code implements it.

Do not change the assertion to make this pass. Continue after understanding
the expected failure.

## Lesson 6: Add a complete result assertion

Extend the first test:

```python
def test_valid_record_is_accepted() -> None:
    from src.validation.schema import validate_record

    result = validate_record(load_fixture("valid_warranty_claim.json"))

    assert result["valid"] is True
    assert result["errors"] == []
    assert result["record"] == load_fixture("valid_warranty_claim.json")
```

Why check `errors`:

- A result cannot be valid while silently retaining errors.

Why check `record`:

- The accepted record must survive validation.
- Later transformation is a separate concern, so Stage 3 preserves it here.

The test still fails until `validate_record` exists.

## Lesson 7: Assert lineage is always present

Production code has two timestamp modes:

```text
Caller supplies a timestamp
  -> preserve that exact timestamp

Caller does not supply a timestamp
  -> generate the current UTC timestamp
```

The caller-supplied mode is useful when the ingestion boundary has already
recorded when the object arrived. Every later component should preserve that
one timestamp instead of generating different timestamps.

The automatically generated mode is the fallback for a direct local call or
another caller that does not already have an ingestion timestamp.

The production-friendly function signature is:

```python
def validate_record(
    record: dict,
    source_object_name: str,
    ingestion_timestamp: str | None = None,
) -> dict:
    ...
```

`None` means no value was supplied. The production implementation then
generates the current UTC timestamp. A supplied string is reused unchanged.

### Test the supplied-timestamp path

Add:

```python
def test_valid_record_has_lineage() -> None:
    from src.validation.schema import validate_record

    result = validate_record(
        load_fixture("valid_warranty_claim.json"),
        source_object_name="fixtures/valid_warranty_claim.json",
        ingestion_timestamp="2027-01-02T00:00:00Z",
    )

    assert result["lineage"] == {
        "schema_version": "1.0",
        "source_object_name": "fixtures/valid_warranty_claim.json",
        "ingestion_timestamp": "2027-01-02T00:00:00Z",
        "source_checksum": result["lineage"]["source_checksum"],
    }
```

Important testing idea:

- The fixed timestamp is not pretending to be the current production time.
- It represents a timestamp received from the ingestion boundary.
- Passing it makes this test reproducible and proves that validation preserves
  the upstream value unchanged.
- Do not calculate or hard-code the checksum yet; first prove the key exists.
- A later test will independently calculate the checksum and compare it.

### Test the generated-timestamp path

Also test that a caller that does not supply a timestamp receives a real UTC
value:

```python
from datetime import datetime, timezone


def test_valid_record_generates_ingestion_timestamp() -> None:
    from src.validation.schema import validate_record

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
```

What this test proves:

- Omitting the optional argument activates generation.
- The generated value is a valid ISO 8601 timestamp.
- The `Z` suffix is interpreted as UTC.
- Generation happened during this function call, between `before` and `after`.

Run both timestamp tests:

```bash
python -m pytest tests/test_validation.py::test_valid_record_has_lineage -q
python -m pytest tests/test_validation.py::test_valid_record_generates_ingestion_timestamp -q
```

The fixed timestamp and the generated timestamp are not competing approaches.
They test the two supported production paths.

## Lesson 8: Test the invalid fixture

Add a test:

```python
def test_invalid_record_is_rejected() -> None:
    from src.validation.schema import validate_record

    result = validate_record(load_fixture("invalid_warranty_claim.json"))

    assert result["valid"] is False
```

Run:

```bash
python -m pytest tests/test_validation.py::test_invalid_record_is_rejected -q
```

Do not immediately check all four errors. First prove the outer behavior:
an invalid record is rejected.

Then collect error codes:

```python
codes = {error["code"] for error in result["errors"]}
```

This is a set comprehension. It creates a set containing every `code` from
each dictionary in `errors`.

Assert:

```python
assert codes == {
    "invalid_claim_id",
    "future_claim_date",
    "invalid_fault_category",
    "invalid_labor_hours",
}
```

A set ignores order because validation can collect independent errors in any
order.

## Lesson 9: Learn parameterized tests

Many tests have the same shape:

```text
input value → expected acceptance
```

Pytest can supply several values to one test:

```python
import pytest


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
    ...
```

Meaning:

- `@pytest.mark.parametrize` is a decorator.
- The test runs once per tuple.
- `value` receives the first element.
- `expected` receives the second element.
- The `...` will be replaced in a later checkpoint with validation logic.

Use one parameterized test only after you understand a normal test function.

## Lesson 10: Duplicate batch validation

Duplicate detection needs more than one record, so call `validate_batch`:

```python
valid = load_fixture("valid_warranty_claim.json")
duplicate = load_fixture("duplicate_warranty_claim.json")

results = validate_batch([valid, duplicate])

assert results[0]["valid"] is True
assert results[1]["valid"] is False
assert "duplicate_claim_id" in {
    error["code"] for error in results[1]["errors"]
}
```

Why this is a batch rule:

- `validate_record` cannot know whether another record has the same ID.
- `validate_batch` sees all records in one source batch.
- The same record in a later independent batch is not a duplicate for this
  exercise.

## Lesson 11: Read and use a test failure

Pytest reports:

```text
FAILED tests/test_validation.py::test_name
```

Read a failure from top to bottom:

1. Which test failed?
2. What line contains the assertion?
3. What actual value was returned?
4. What value did you expect?
5. Which single rule explains the difference?

Never fix by deleting the assertion.

Run one test:

```bash
python -m pytest tests/test_validation.py::test_name -q
```

Run all file tests:

```bash
python -m pytest tests/test_validation.py -q
```

## Lesson 12: Keep tests independent

Each test should:

- Arrange input.
- Act by calling one production function.
- Assert one behavior.

This is often called **Arrange, Act, Assert**:

```python
def test_example() -> None:
    record = load_fixture("valid_warranty_claim.json")  # Arrange
    result = validate_record(record)                    # Act
    assert result["valid"] is True                     # Assert
```

Avoid tests that depend on another test running first. Pytest may run tests in
a different order.

## Practice sequence

After writing each lesson, report:

```text
Checkpoint completed
What I added:
What I understand:
What I do not yet understand:
Test result:
```

Then ask:

```text
Give me the next Python testing lesson, one small block at a time.
```

The agent should explain and inspect the learner's written code, but it should
not replace the learner's work unless the learner explicitly asks.

## Final commands

When all intended tests exist:

```bash
python -m pytest tests/test_validation.py -q
python -m compileall -q src tests
git diff --check
```

Only report them as passed after their output confirms success.
