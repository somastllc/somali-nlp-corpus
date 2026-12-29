from __future__ import annotations

import json

from conftest import conversation_record, instruction_record

from somali_sft.cli import main
from somali_sft.export import read_jsonl, write_jsonl


def test_cli_validate_valid_file(tmp_path):
    path = tmp_path / "records.jsonl"
    write_jsonl(path, [instruction_record()])
    report = tmp_path / "report.json"
    assert main(["validate", str(path), "--report", str(report)]) == 0
    assert json.loads(report.read_text(encoding="utf-8"))["valid"] is True


def test_cli_validate_invalid_file(tmp_path):
    path = tmp_path / "records.jsonl"
    record = instruction_record()
    del record["output"]
    write_jsonl(path, [record])
    assert main(["validate", str(path)]) == 1


def test_cli_run_exports_splits(tmp_path):
    records = [
        instruction_record(f"test-{index:04d}", output=f"distinct output {index}")
        for index in range(6)
    ]
    records.append(conversation_record())
    input_path = tmp_path / "records.jsonl"
    write_jsonl(input_path, records)
    output_dir = tmp_path / "out"
    assert main(["run", str(input_path), "--output-dir", str(output_dir)]) == 0
    assert (output_dir / "manifest.json").exists()
    assert (output_dir / "stats.json").exists()
    assert (output_dir / "dedup_report.json").exists()
    for split in ("train", "validation", "test"):
        assert (output_dir / "splits" / f"{split}.jsonl").exists()
        assert (output_dir / "splits" / f"{split}.parquet").exists()
    exported = []
    for split in ("train", "validation", "test"):
        exported.extend(read_jsonl(output_dir / "splits" / f"{split}.jsonl"))
    assert len(exported) == len(records)
