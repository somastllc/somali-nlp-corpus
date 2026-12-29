from __future__ import annotations

from conftest import conversation_record, instruction_record


def test_valid_instruction_record(validator):
    result = validator.validate_record(instruction_record())
    assert result.valid, [issue.to_dict() for issue in result.issues]


def test_valid_conversation_record(validator):
    result = validator.validate_record(conversation_record())
    assert result.valid, [issue.to_dict() for issue in result.issues]


def test_missing_required_field_is_rejected(validator):
    record = instruction_record()
    del record["output"]
    result = validator.validate_record(record)
    assert not result.valid
    assert any(issue.code == "schema_violation" for issue in result.issues)


def test_unknown_field_is_rejected(validator):
    record = instruction_record(unexpected="value")
    result = validator.validate_record(record)
    assert not result.valid
    assert any("unexpected" in issue.message for issue in result.issues)


def test_invalid_dialect_is_rejected(validator):
    result = validator.validate_record(instruction_record(dialect="standard"))
    assert not result.valid


def test_invalid_category_is_rejected(validator):
    result = validator.validate_record(instruction_record(task_category="not_a_category"))
    assert not result.valid
