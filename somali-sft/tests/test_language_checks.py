from __future__ import annotations

from conftest import instruction_record

from somali_sft.language_checks import advisory_somali_checks, has_error_flags


def _codes(flags):
    return {flag.code for flag in flags}


def test_replacement_character_is_error():
    flags = advisory_somali_checks(instruction_record(output="waa \ufffd test"))
    assert "replacement_character" in _codes(flags)
    assert has_error_flags(flags)


def test_control_character_is_error():
    flags = advisory_somali_checks(instruction_record(output="test\x00output"))
    assert "control_character" in _codes(flags)


def test_placeholder_output_is_error():
    flags = advisory_somali_checks(instruction_record(output="nan"))
    assert "placeholder_text" in _codes(flags)
    assert has_error_flags(flags)


def test_low_stopword_signal_is_advisory():
    flags = advisory_somali_checks(instruction_record(output="alpha beta gamma delta epsilon"))
    assert "low_somali_stopword_signal" in _codes(flags)
    assert not has_error_flags(flags)


def test_repeated_words_are_flagged():
    flags = advisory_somali_checks(instruction_record(output="waa iyo oo in in in in in ka"))
    assert "repeated_tokens" in _codes(flags)
