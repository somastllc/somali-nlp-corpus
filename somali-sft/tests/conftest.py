from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from somali_sft.validate import SomaliSFTValidator


def instruction_record(record_id: str = "test-0001", **overrides: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "schema_version": 1,
        "schema_type": "instruction_response",
        "id": record_id,
        "task_category": "general_instruction_following",
        "languages": ["so"],
        "dialect": "unknown",
        "dialect_source": "unknown",
        "register": "unknown",
        "register_source": "unknown",
        "provenance": {
            "origin": "original",
            "source_id": "original-somali-sft",
            "collected_at": "2026-12-29T00:00:00Z",
        },
        "authoring_method": "human_authored",
        "license": "CC-BY-4.0",
        "attribution": "test attribution",
        "verification": {"status": "unverified"},
        "instruction": "test instruction",
        "input": "",
        "output": "test output",
    }
    record.update(overrides)
    return deepcopy(record)


def conversation_record(record_id: str = "test-conv-0001", **overrides: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "schema_version": 1,
        "schema_type": "conversation",
        "id": record_id,
        "task_category": "multi_turn_conversation",
        "languages": ["so"],
        "dialect": "unknown",
        "dialect_source": "unknown",
        "register": "unknown",
        "register_source": "unknown",
        "provenance": {
            "origin": "original",
            "source_id": "original-somali-sft",
            "collected_at": "2026-12-29T00:00:00Z",
        },
        "authoring_method": "human_authored",
        "license": "CC-BY-4.0",
        "attribution": "test attribution",
        "verification": {"status": "unverified"},
        "messages": [
            {"role": "user", "content": "test question one"},
            {"role": "assistant", "content": "test answer one"},
            {"role": "user", "content": "test question two"},
            {"role": "assistant", "content": "test answer two"},
        ],
    }
    record.update(overrides)
    return deepcopy(record)


def translation_record(record_id: str = "test-trans-0001", **overrides: Any) -> dict[str, Any]:
    record = instruction_record(
        record_id=record_id,
        task_category="english_to_somali_translation",
        languages=["en", "so"],
        authoring_method="human_translated",
        provenance={
            "origin": "translated",
            "source_id": "original-somali-sft",
            "collected_at": "2026-12-29T00:00:00Z",
        },
        translation={
            "source_language": "en",
            "target_language": "so",
            "method": "human",
            "source_license": "CC-BY-4.0",
            "derivative_license": "CC-BY-4.0",
            "post_edited": False,
        },
        instruction="test source text",
        output="test target text",
    )
    record.update(overrides)
    return deepcopy(record)


@pytest.fixture
def validator() -> SomaliSFTValidator:
    return SomaliSFTValidator()
