from __future__ import annotations

from conftest import translation_record

from somali_sft.translation_checks import advisory_translation_checks


def _codes(flags):
    return {flag.code for flag in flags}


def test_missing_translation_metadata_is_error():
    record = translation_record()
    del record["translation"]
    flags = advisory_translation_checks(record)
    assert "translation_metadata_missing" in _codes(flags)


def test_direction_mismatch_is_error():
    record = translation_record()
    record["translation"]["source_language"] = "so"
    record["translation"]["target_language"] = "en"
    flags = advisory_translation_checks(record)
    assert "translation_direction_mismatch" in _codes(flags)


def test_identical_source_target_is_warning():
    record = translation_record(output="test source text")
    flags = advisory_translation_checks(record)
    assert "translation_identical_source_target" in _codes(flags)


def test_length_ratio_outlier_is_warning():
    record = translation_record(
        instruction="this is a sufficiently long source sentence for ratio checking",
        output="x",
    )
    flags = advisory_translation_checks(record)
    assert "translation_length_ratio_outlier" in _codes(flags)
