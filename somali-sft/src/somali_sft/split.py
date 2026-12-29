"""Deterministic grouped and category-stratified splitting."""

from __future__ import annotations

import hashlib
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

SPLIT_NAMES = ("train", "validation", "test")


@dataclass
class SplitResult:
    splits: dict[str, list[dict[str, Any]]]
    group_assignment: dict[str, str]
    seed: int
    ratios: dict[str, float]
    category_targets: dict[str, dict[str, int]]


def _normalize_ratios(ratios: dict[str, float] | None) -> dict[str, float]:
    normalized = (
        {"train": 0.9, "validation": 0.05, "test": 0.05}
        if ratios is None
        else {name: float(ratios[name]) for name in SPLIT_NAMES}
    )
    if any(value < 0 for value in normalized.values()):
        raise ValueError("split ratios must be non-negative")
    total = sum(normalized.values())
    if not math.isclose(total, 1.0, rel_tol=0.0, abs_tol=1e-6):
        raise ValueError("split ratios must sum to 1.0")
    if normalized["train"] <= 0:
        raise ValueError("train ratio must be positive")
    return normalized


def _target_counts(total: int, ratios: dict[str, float]) -> dict[str, int]:
    if total <= 0:
        return {name: 0 for name in SPLIT_NAMES}
    if total == 1:
        return {"train": 1, "validation": 0, "test": 0}
    if total == 2:
        if ratios["validation"] >= ratios["test"]:
            return {"train": 1, "validation": 1, "test": 0}
        return {"train": 1, "validation": 0, "test": 1}

    raw = {name: total * ratios[name] for name in SPLIT_NAMES}
    counts = {name: math.floor(raw[name]) for name in SPLIT_NAMES}
    remaining = total - sum(counts.values())
    fractional = sorted(
        SPLIT_NAMES,
        key=lambda name: (-(raw[name] - counts[name]), SPLIT_NAMES.index(name)),
    )
    for name in fractional[:remaining]:
        counts[name] += 1

    if total >= 3:
        for name in ("validation", "test"):
            if ratios[name] > 0 and counts[name] == 0:
                if counts["train"] > 1:
                    counts["train"] -= 1
                    counts[name] += 1
    return counts


def record_group_key(record: dict[str, Any], groups: dict[str, str] | None = None) -> str:
    record_id = str(record["id"])
    if groups and record_id in groups:
        return str(groups[record_id])
    meta = record.get("meta")
    if (
        isinstance(meta, dict)
        and isinstance(meta.get("group_id"), str)
        and meta["group_id"].strip()
    ):
        return meta["group_id"]
    provenance = record.get("provenance")
    if isinstance(provenance, dict):
        source_id = provenance.get("source_id")
        source_record_id = provenance.get("source_record_id")
        if (
            isinstance(source_id, str)
            and isinstance(source_record_id, str)
            and source_id
            and source_record_id
        ):
            return f"{source_id}:{source_record_id}"
    return record_id


def _stable_order_key(seed: int, group_id: str) -> str:
    return hashlib.sha256(f"{seed}:{group_id}".encode("utf-8")).hexdigest()


def split_records(
    records: list[dict[str, Any]],
    *,
    ratios: dict[str, float] | None = None,
    seed: int = 42,
    groups: dict[str, str] | None = None,
) -> SplitResult:
    normalized_ratios = _normalize_ratios(ratios)
    grouped_records: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        grouped_records[record_group_key(record, groups)].append(record)

    category_groups: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for group_id, group_records in grouped_records.items():
        categories = Counter(
            str(record.get("task_category", "unknown")) for record in group_records
        )
        primary_category = sorted(categories.items(), key=lambda item: (-item[1], item[0]))[0][0]
        category_groups[primary_category][group_id] = group_records

    splits: dict[str, list[dict[str, Any]]] = {name: [] for name in SPLIT_NAMES}
    group_assignment: dict[str, str] = {}
    category_targets: dict[str, dict[str, int]] = {}

    for category in sorted(category_groups):
        groups_in_category = category_groups[category]
        category_records = [
            record for group_records in groups_in_category.values() for record in group_records
        ]
        targets = _target_counts(len(category_records), normalized_ratios)
        category_targets[category] = targets
        current = {name: 0 for name in SPLIT_NAMES}

        ordered_group_ids = sorted(
            groups_in_category,
            key=lambda group_id: _stable_order_key(seed, group_id),
        )
        for group_id in ordered_group_ids:
            group_records = groups_in_category[group_id]
            size = len(group_records)
            candidates = [name for name in SPLIT_NAMES if targets[name] > 0] or ["train"]
            chosen = min(
                candidates,
                key=lambda name: (
                    (current[name] + size) / targets[name],
                    SPLIT_NAMES.index(name),
                ),
            )
            current[chosen] += size
            group_assignment[group_id] = chosen
            splits[chosen].extend(group_records)

    for name in SPLIT_NAMES:
        splits[name].sort(key=lambda record: str(record["id"]))

    return SplitResult(
        splits=splits,
        group_assignment=group_assignment,
        seed=seed,
        ratios=normalized_ratios,
        category_targets=category_targets,
    )
