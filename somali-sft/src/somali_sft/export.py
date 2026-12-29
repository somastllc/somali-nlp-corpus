"""JSONL and Parquet export helpers for Somali-SFT."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import pyarrow as pa
import pyarrow.parquet as pq

PROVENANCE_FIELDS = (
    "origin",
    "source_id",
    "source_url",
    "source_record_id",
    "collected_at",
    "contributor",
    "notes",
)
TRANSLATION_FIELDS = (
    "source_language",
    "target_language",
    "method",
    "tool_or_model",
    "source_license",
    "derivative_license",
    "post_edited",
    "notes",
)
VERIFICATION_FIELDS = ("status", "review_scope", "reviewed_at", "notes")

PARQUET_SCHEMA = pa.schema(
    [
        pa.field("schema_version", pa.int32()),
        pa.field("schema_type", pa.string()),
        pa.field("id", pa.string()),
        pa.field("task_category", pa.string()),
        pa.field("languages", pa.list_(pa.string())),
        pa.field("dialect", pa.string()),
        pa.field("dialect_source", pa.string()),
        pa.field("register", pa.string()),
        pa.field("register_source", pa.string()),
        pa.field(
            "provenance",
            pa.struct([pa.field(name, pa.string()) for name in PROVENANCE_FIELDS]),
        ),
        pa.field("authoring_method", pa.string()),
        pa.field("license", pa.string()),
        pa.field("attribution", pa.string()),
        pa.field(
            "translation",
            pa.struct(
                [
                    pa.field("source_language", pa.string()),
                    pa.field("target_language", pa.string()),
                    pa.field("method", pa.string()),
                    pa.field("tool_or_model", pa.string()),
                    pa.field("source_license", pa.string()),
                    pa.field("derivative_license", pa.string()),
                    pa.field("post_edited", pa.bool_()),
                    pa.field("notes", pa.string()),
                ]
            ),
        ),
        pa.field(
            "verification",
            pa.struct(
                [
                    pa.field("status", pa.string()),
                    pa.field("review_scope", pa.list_(pa.string())),
                    pa.field("reviewed_at", pa.string()),
                    pa.field("notes", pa.string()),
                ]
            ),
        ),
        pa.field("instruction", pa.string()),
        pa.field("input", pa.string()),
        pa.field("output", pa.string()),
        pa.field("system", pa.string()),
        pa.field(
            "messages",
            pa.list_(pa.struct([pa.field("role", pa.string()), pa.field("content", pa.string())])),
        ),
        pa.field("tags", pa.list_(pa.string())),
        pa.field("meta_json", pa.string()),
    ]
)


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"invalid JSON on line {line_number} of {path}: {error}"
                ) from error
    return records


def write_jsonl(path: str | Path, records: Iterable[dict[str, Any]]) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True))
            handle.write("\n")


def _struct_value(value: Any, fields: tuple[str, ...]) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    return {name: value.get(name) for name in fields}


def _parquet_row(record: dict[str, Any]) -> dict[str, Any]:
    messages = record.get("messages")
    meta = record.get("meta")
    return {
        "schema_version": record.get("schema_version"),
        "schema_type": record.get("schema_type"),
        "id": record.get("id"),
        "task_category": record.get("task_category"),
        "languages": record.get("languages"),
        "dialect": record.get("dialect"),
        "dialect_source": record.get("dialect_source"),
        "register": record.get("register"),
        "register_source": record.get("register_source"),
        "provenance": _struct_value(record.get("provenance"), PROVENANCE_FIELDS),
        "authoring_method": record.get("authoring_method"),
        "license": record.get("license"),
        "attribution": record.get("attribution"),
        "translation": _struct_value(record.get("translation"), TRANSLATION_FIELDS),
        "verification": _struct_value(record.get("verification"), VERIFICATION_FIELDS),
        "instruction": record.get("instruction"),
        "input": record.get("input"),
        "output": record.get("output"),
        "system": record.get("system"),
        "messages": [
            {"role": message.get("role"), "content": message.get("content")}
            for message in messages
            if isinstance(message, dict)
        ]
        if isinstance(messages, list)
        else None,
        "tags": record.get("tags"),
        "meta_json": json.dumps(meta, ensure_ascii=False, sort_keys=True)
        if isinstance(meta, dict)
        else None,
    }


def write_parquet(path: str | Path, records: Iterable[dict[str, Any]]) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rows = [_parquet_row(record) for record in records]
    table = pa.Table.from_pylist(rows, schema=PARQUET_SCHEMA)
    pq.write_table(table, output_path)


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_manifest(
    path: str | Path,
    files: dict[str, str | Path],
    metadata: dict[str, Any] | None = None,
    *,
    generated_at: str | None = None,
) -> dict[str, Any]:
    manifest_path = Path(path)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    entries: dict[str, Any] = {}
    for relative_name, file_path in sorted(files.items()):
        resolved = Path(file_path)
        entries[relative_name] = {
            "sha256": sha256_file(resolved),
            "bytes": resolved.stat().st_size,
        }
    manifest = {
        "manifest_version": 1,
        "generated_at": generated_at or datetime.now(timezone.utc).isoformat(),
        "files": entries,
        "metadata": metadata or {},
    }
    with manifest_path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
    return manifest


def relative_file_map(base_dir: str | Path, paths: Iterable[str | Path]) -> dict[str, str]:
    base = Path(base_dir)
    return {str(Path(path).relative_to(base)).replace("\\", "/"): str(path) for path in paths}
