from __future__ import annotations

from conftest import instruction_record

from somali_sft.dedup import (
    DedupConfig,
    canonical_text,
    deduplicate,
    exact_hash,
    jaccard,
    word_shingles,
)


def test_exact_duplicate_keeps_preferred_record():
    plain = instruction_record("test-a", output="test shared output with enough words for dedup")
    reviewed = instruction_record(
        "test-b",
        output="test shared output with enough words for dedup",
        verification={
            "status": "human_reviewed",
            "review_scope": ["linguistic"],
            "reviewed_at": "2026-12-29T00:00:00Z",
        },
    )
    result = deduplicate([plain, reviewed])
    assert [record["id"] for record in result.kept] == ["test-b"]
    assert result.removed_to_canonical == {"test-a": "test-b"}


def test_near_duplicate_is_removed():
    base_words = [f"word{index}" for index in range(40)]
    left = instruction_record(
        "test-left", instruction="test", input="", output=" ".join(base_words)
    )
    changed_words = list(base_words)
    changed_words[15] = "different"
    right = instruction_record(
        "test-right",
        instruction="test",
        input="",
        output=" ".join(changed_words),
    )
    result = deduplicate([left, right], DedupConfig(shingle_k=3, k_hashes=64, bands=16, rows=4))
    assert len(result.kept) == 1
    assert len(result.removed_to_canonical) == 1
    assert result.stats["duplicate_clusters"] == 1


def test_distinct_records_are_kept():
    left = instruction_record("test-left", output="alpha beta gamma delta epsilon zeta eta")
    right = instruction_record("test-right", output="one two three four five six seven")
    result = deduplicate([left, right])
    assert len(result.kept) == 2
    assert result.removed_to_canonical == {}


def test_output_duplicate_groups_are_reported():
    left = instruction_record("test-left", instruction="first prompt", output="same output text")
    right = instruction_record("test-right", instruction="second prompt", output="same output text")
    result = deduplicate([left, right])
    assert len(result.kept) == 2
    assert len(result.output_duplicate_groups) == 1
    group = next(iter(result.output_duplicate_groups.values()))
    assert group == ["test-left", "test-right"]


def test_canonical_text_and_hash_are_stable():
    record = instruction_record()
    assert canonical_text(record) == canonical_text(instruction_record())
    assert len(exact_hash(record)) == 64


def test_shingles_and_jaccard():
    assert word_shingles("one two", 3) == set()
    left = word_shingles("one two three four five", 3)
    right = word_shingles("one two three four five", 3)
    assert jaccard(left, right) == 1.0
