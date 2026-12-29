from __future__ import annotations

import json

import pyarrow.parquet as pq
from conftest import conversation_record, instruction_record

from somali_sft.export import (
    read_jsonl,
    sha256_file,
    write_jsonl,
    write_manifest,
    write_parquet,
)
from somali_sft.stats import compute_stats


def test_jsonl_roundtrip(tmp_path):
    records = [instruction_record(), conversation_record()]
    path = tmp_path / "records.jsonl"
    write_jsonl(path, records)
    loaded = read_jsonl(path)
    assert loaded == records


def test_parquet_roundtrip(tmp_path):
    records = [instruction_record(), conversation_record()]
    path = tmp_path / "records.parquet"
    write_parquet(path, records)
    table = pq.read_table(path)
    assert table.num_rows == 2
    rows = table.to_pylist()
    assert rows[0]["id"] == "test-0001"
    assert rows[0]["instruction"] == "test instruction"
    assert rows[1]["messages"][0]["role"] == "user"


def test_empty_parquet_export(tmp_path):
    path = tmp_path / "empty.parquet"
    write_parquet(path, [])
    table = pq.read_table(path)
    assert table.num_rows == 0


def test_manifest_checksums(tmp_path):
    data_path = tmp_path / "data.jsonl"
    write_jsonl(data_path, [instruction_record()])
    manifest_path = tmp_path / "manifest.json"
    manifest = write_manifest(
        manifest_path,
        {"data.jsonl": str(data_path)},
        {"note": "test"},
        generated_at="2026-12-29T00:00:00+00:00",
    )
    loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert loaded == manifest
    assert loaded["files"]["data.jsonl"]["sha256"] == sha256_file(data_path)
    assert loaded["files"]["data.jsonl"]["bytes"] == data_path.stat().st_size


def test_stats_are_computed_from_records():
    stats = compute_stats([instruction_record(), conversation_record()])
    assert stats["total_records"] == 2
    assert stats["by_schema_type"] == {"conversation": 1, "instruction_response": 1}
    assert stats["by_dialect"] == {"unknown": 2}
    assert stats["total_words"] > 0
