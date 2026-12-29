from __future__ import annotations

from conftest import conversation_record, instruction_record, translation_record


def _codes(validator, record):
    return {issue.code for issue in validator.validate_record(record).issues}


def test_whitespace_only_output_is_rejected(validator):
    assert "empty_field" in _codes(validator, instruction_record(output="   "))


def test_conversation_must_alternate_roles(validator):
    record = conversation_record(
        messages=[
            {"role": "user", "content": "test one"},
            {"role": "user", "content": "test two"},
            {"role": "assistant", "content": "test answer"},
        ],
        task_category="question_answering",
    )
    assert "conversation_structure" in _codes(validator, record)


def test_multi_turn_requires_two_exchanges(validator):
    record = conversation_record(
        messages=[
            {"role": "user", "content": "test one"},
            {"role": "assistant", "content": "test answer"},
        ]
    )
    assert "multi_turn_requires_two_exchanges" in _codes(validator, record)


def test_category_schema_mismatch(validator):
    record = instruction_record(task_category="multi_turn_conversation")
    assert "category_schema_mismatch" in _codes(validator, record)


def test_translation_metadata_required(validator):
    record = translation_record()
    del record["translation"]
    assert "translation_metadata_required" in _codes(validator, record)


def test_translation_direction_mismatch(validator):
    record = translation_record()
    record["translation"]["source_language"] = "so"
    record["translation"]["target_language"] = "en"
    assert "translation_direction_mismatch" in _codes(validator, record)


def test_unknown_source_and_license(validator):
    record = instruction_record(license="UNKNOWN-LICENSE")
    record["provenance"]["source_id"] = "unknown-source"
    codes = _codes(validator, record)
    assert "unknown_source" in codes
    assert "unknown_license" in codes


def test_source_license_mismatch(validator):
    record = instruction_record(license="MIT")
    assert "license_source_mismatch" in _codes(validator, record)


def test_attribution_required(validator):
    record = instruction_record(attribution="   ")
    assert "attribution_required" in _codes(validator, record)


def test_human_reviewed_requires_scope_and_timestamp(validator):
    record = instruction_record(verification={"status": "human_reviewed"})
    assert "human_review_incomplete" in _codes(validator, record)


def test_review_metadata_requires_human_reviewed(validator):
    record = instruction_record(
        verification={
            "status": "automated_checked",
            "review_scope": ["linguistic"],
            "reviewed_at": "2026-12-29T00:00:00Z",
        }
    )
    assert "review_metadata_without_human_review" in _codes(validator, record)


def test_human_reviewed_record_is_valid(validator):
    record = instruction_record(
        verification={
            "status": "human_reviewed",
            "review_scope": ["linguistic", "response_quality"],
            "reviewed_at": "2026-12-29T00:00:00Z",
        }
    )
    assert validator.validate_record(record).valid


def test_batch_detects_duplicate_ids(validator):
    result = validator.validate_records(
        [instruction_record("test-1"), instruction_record("test-1")]
    )
    assert not result.valid
    assert result.duplicate_ids == ["test-1"]
