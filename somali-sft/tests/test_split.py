from __future__ import annotations

import pytest
from conftest import instruction_record

from somali_sft.split import split_records


def _records(count: int = 60) -> list[dict]:
    categories = [
        "general_instruction_following",
        "question_answering",
        "summarization",
        "writing_assistance",
    ]
    return [
        instruction_record(
            f"test-{index:04d}",
            task_category=categories[index % len(categories)],
        )
        for index in range(count)
    ]


def test_split_is_deterministic():
    records = _records()
    first = split_records(records, seed=42)
    second = split_records(records, seed=42)
    assert [[r["id"] for r in first.splits[name]] for name in ("train", "validation", "test")] == [
        [r["id"] for r in second.splits[name]] for name in ("train", "validation", "test")
    ]


def test_split_has_all_records_once():
    records = _records()
    result = split_records(records, seed=42)
    ids = [r["id"] for name in ("train", "validation", "test") for r in result.splits[name]]
    assert len(ids) == len(records)
    assert len(set(ids)) == len(ids)


def test_split_keeps_groups_together():
    records = _records(20)
    groups = {record["id"]: f"group-{index // 4}" for index, record in enumerate(records)}
    result = split_records(records, seed=42, groups=groups)
    seen: dict[str, str] = {}
    for split_name, split_records_list in result.splits.items():
        for record in split_records_list:
            group_id = groups[record["id"]]
            assert seen.setdefault(group_id, split_name) == split_name


def test_split_supports_source_record_grouping():
    records = _records(10)
    for index, record in enumerate(records):
        record["provenance"]["source_record_id"] = f"upstream-{index // 2}"
    result = split_records(records, seed=42)
    seen: dict[str, str] = {}
    for split_name, split_records_list in result.splits.items():
        for record in split_records_list:
            key = record["provenance"]["source_record_id"]
            assert seen.setdefault(key, split_name) == split_name


def test_split_places_all_categories_in_each_split_when_possible():
    result = split_records(_records(60), seed=42)
    for split_name, split_records_list in result.splits.items():
        categories = {record["task_category"] for record in split_records_list}
        assert len(categories) == 4, split_name


def test_invalid_ratios_are_rejected():
    with pytest.raises(ValueError, match="sum to 1.0"):
        split_records(_records(10), ratios={"train": 0.8, "validation": 0.1, "test": 0.2})
