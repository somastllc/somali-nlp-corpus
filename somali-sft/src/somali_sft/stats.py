"""Dataset statistics computed from actual records."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

WHITESPACE = re.compile(r"\s+")


def _record_content(record: dict[str, Any]) -> list[str]:
    if record.get("schema_type") == "conversation":
        messages = record.get("messages")
        if not isinstance(messages, list):
            return []
        return [
            message["content"]
            for message in messages
            if isinstance(message, dict) and isinstance(message.get("content"), str)
        ]
    return [
        record[field_name]
        for field_name in ("system", "instruction", "input", "output")
        if isinstance(record.get(field_name), str) and record.get(field_name)
    ]


def _counts(records: list[dict[str, Any]], extractor: Any) -> dict[str, int]:
    counts = Counter(extractor(record) for record in records)
    return {str(key): count for key, count in sorted(counts.items())}


def compute_stats(records: list[dict[str, Any]]) -> dict[str, Any]:
    total_characters = 0
    total_words = 0
    for record in records:
        for text in _record_content(record):
            total_characters += len(text)
            total_words += len(WHITESPACE.sub(" ", text).strip().split())

    def provenance_value(field_name: str) -> Any:
        def extractor(record: dict[str, Any]) -> Any:
            provenance = record.get("provenance")
            return (
                provenance.get(field_name, "unknown") if isinstance(provenance, dict) else "unknown"
            )

        return extractor

    return {
        "total_records": len(records),
        "total_characters": total_characters,
        "total_words": total_words,
        "by_schema_type": _counts(records, lambda record: record.get("schema_type", "unknown")),
        "by_task_category": _counts(records, lambda record: record.get("task_category", "unknown")),
        "by_dialect": _counts(records, lambda record: record.get("dialect", "unknown")),
        "by_register": _counts(records, lambda record: record.get("register", "unknown")),
        "by_language": _counts(
            records,
            lambda record: (
                ",".join(sorted(record.get("languages", [])))
                if isinstance(record.get("languages"), list)
                else "unknown"
            ),
        ),
        "by_source": _counts(records, provenance_value("source_id")),
        "by_origin": _counts(records, provenance_value("origin")),
        "by_authoring_method": _counts(
            records, lambda record: record.get("authoring_method", "unknown")
        ),
        "by_license": _counts(records, lambda record: record.get("license", "unknown")),
        "by_verification_status": _counts(
            records,
            lambda record: (
                record.get("verification", {}).get("status", "unknown")
                if isinstance(record.get("verification"), dict)
                else "unknown"
            ),
        ),
    }
