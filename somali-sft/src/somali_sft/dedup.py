"""Exact and near-duplicate detection for Somali-SFT records."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

PRIME = (1 << 61) - 1
WHITESPACE = re.compile(r"\s+")


@dataclass(frozen=True)
class DedupConfig:
    shingle_k: int = 3
    k_hashes: int = 64
    bands: int = 16
    rows: int = 4
    jaccard_threshold: float = 0.8
    seed: int = 0

    def __post_init__(self) -> None:
        if self.shingle_k < 1:
            raise ValueError("shingle_k must be >= 1")
        if self.k_hashes < 1 or self.bands < 1 or self.rows < 1:
            raise ValueError("k_hashes, bands, and rows must be >= 1")
        if self.bands * self.rows != self.k_hashes:
            raise ValueError("bands * rows must equal k_hashes")
        if not 0.0 <= self.jaccard_threshold <= 1.0:
            raise ValueError("jaccard_threshold must be between 0 and 1")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DedupConfig:
        return cls(
            shingle_k=int(data.get("shingle_k", 3)),
            k_hashes=int(data.get("k_hashes", 64)),
            bands=int(data.get("bands", 16)),
            rows=int(data.get("rows", 4)),
            jaccard_threshold=float(data.get("jaccard_threshold", 0.8)),
            seed=int(data.get("seed", 0)),
        )


@dataclass
class DedupResult:
    kept: list[dict[str, Any]]
    removed_to_canonical: dict[str, str]
    cluster_of: dict[str, str]
    duplicate_clusters: list[list[str]]
    output_duplicate_groups: dict[str, list[str]]
    stats: dict[str, int]

    def to_report(self) -> dict[str, Any]:
        return {
            "stats": self.stats,
            "removed_to_canonical": self.removed_to_canonical,
            "duplicate_clusters": self.duplicate_clusters,
            "output_duplicate_groups": self.output_duplicate_groups,
        }


def normalize_for_comparison(text: str) -> str:
    lowered = unicodedata.normalize("NFC", text).lower()
    return WHITESPACE.sub(" ", lowered).strip()


def canonical_text(record: dict[str, Any]) -> str:
    if record.get("schema_type") == "conversation":
        messages = record.get("messages")
        if not isinstance(messages, list):
            return ""
        parts = [
            f"{message.get('role', '')}:{message.get('content', '')}"
            for message in messages
            if isinstance(message, dict)
        ]
        return normalize_for_comparison("\n".join(parts))

    parts = []
    for field_name in ("system", "instruction", "input", "output"):
        value = record.get(field_name)
        if isinstance(value, str) and value.strip():
            parts.append(value)
    return normalize_for_comparison("\n".join(parts))


def exact_hash(record: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_text(record).encode("utf-8")).hexdigest()


def assistant_texts(record: dict[str, Any]) -> list[str]:
    if record.get("schema_type") == "conversation":
        messages = record.get("messages")
        if not isinstance(messages, list):
            return []
        return [
            message["content"]
            for message in messages
            if isinstance(message, dict)
            and message.get("role") == "assistant"
            and isinstance(message.get("content"), str)
        ]
    output = record.get("output")
    return [output] if isinstance(output, str) else []


def _digest_int(text: str) -> int:
    return int.from_bytes(hashlib.blake2b(text.encode("utf-8"), digest_size=8).digest(), "big")


def word_shingles(text: str, k: int) -> set[int]:
    tokens = normalize_for_comparison(text).split()
    if len(tokens) < k:
        return set()
    return {
        _digest_int(" ".join(tokens[index : index + k])) for index in range(len(tokens) - k + 1)
    }


def _shingles_for_record(record: dict[str, Any], k: int) -> set[int]:
    tokens = canonical_text(record).split()
    if len(tokens) < k:
        return set()
    return {
        _digest_int(" ".join(tokens[index : index + k])) for index in range(len(tokens) - k + 1)
    }


def jaccard(left: set[int], right: set[int]) -> float:
    if not left and not right:
        return 1.0
    union = left | right
    if not union:
        return 1.0
    return len(left & right) / len(union)


class MinHasher:
    def __init__(self, k_hashes: int, seed: int) -> None:
        coefficients: list[tuple[int, int]] = []
        for index in range(k_hashes):
            a_bytes = hashlib.blake2b(f"{seed}:a:{index}".encode(), digest_size=8).digest()
            b_bytes = hashlib.blake2b(f"{seed}:b:{index}".encode(), digest_size=8).digest()
            a = int.from_bytes(a_bytes, "big") % PRIME or 1
            b = int.from_bytes(b_bytes, "big") % PRIME
            coefficients.append((a, b))
        self._coefficients = coefficients

    def signature(self, shingles: set[int]) -> tuple[int, ...]:
        if not shingles:
            return ()
        signature = [PRIME] * len(self._coefficients)
        for shingle in shingles:
            for index, (a, b) in enumerate(self._coefficients):
                value = (a * shingle + b) % PRIME
                if value < signature[index]:
                    signature[index] = value
        return tuple(signature)


def lsh_candidates(
    signatures: list[tuple[int, ...]], *, bands: int, rows: int
) -> set[tuple[int, int]]:
    buckets: dict[tuple[int, tuple[int, ...]], list[int]] = defaultdict(list)
    for index, signature in enumerate(signatures):
        if not signature:
            continue
        for band in range(bands):
            start = band * rows
            buckets[(band, signature[start : start + rows])].append(index)
    pairs: set[tuple[int, int]] = set()
    for bucket in buckets.values():
        if len(bucket) < 2:
            continue
        for left_pos in range(len(bucket)):
            for right_pos in range(left_pos + 1, len(bucket)):
                left, right = sorted((bucket[left_pos], bucket[right_pos]))
                pairs.add((left, right))
    return pairs


class _UnionFind:
    def __init__(self, size: int) -> None:
        self._parent = list(range(size))

    def find(self, item: int) -> int:
        while self._parent[item] != item:
            self._parent[item] = self._parent[self._parent[item]]
            item = self._parent[item]
        return item

    def union(self, left: int, right: int) -> None:
        root_left = self.find(left)
        root_right = self.find(right)
        if root_left != root_right:
            self._parent[root_right] = root_left


def _canonical_key(record: dict[str, Any]) -> tuple[int, int, int, str]:
    origin = (
        record.get("provenance", {}).get("origin")
        if isinstance(record.get("provenance"), dict)
        else None
    )
    origin_score = {"original": 3, "third_party": 2, "translated": 1, "synthetic": 0}.get(origin, 0)
    status = (
        record.get("verification", {}).get("status")
        if isinstance(record.get("verification"), dict)
        else None
    )
    verification_score = {"human_reviewed": 2, "automated_checked": 1, "unverified": 0}.get(
        status, 0
    )
    return (
        origin_score,
        verification_score,
        len(canonical_text(record)),
        str(record.get("id", "")),
    )


def deduplicate(records: list[dict[str, Any]], config: DedupConfig | None = None) -> DedupResult:
    cfg = config or DedupConfig()
    ids = [str(record.get("id", "")) for record in records]
    if len(set(ids)) != len(ids):
        raise ValueError("record ids must be unique before deduplication")

    union_find = _UnionFind(len(records))

    exact_groups: dict[str, list[int]] = defaultdict(list)
    for index, record in enumerate(records):
        exact_groups[exact_hash(record)].append(index)
    for indices in exact_groups.values():
        for index in indices[1:]:
            union_find.union(indices[0], index)

    shingle_sets = [_shingles_for_record(record, cfg.shingle_k) for record in records]
    hasher = MinHasher(cfg.k_hashes, cfg.seed)
    signatures = [hasher.signature(shingles) for shingles in shingle_sets]
    for left, right in lsh_candidates(signatures, bands=cfg.bands, rows=cfg.rows):
        if jaccard(shingle_sets[left], shingle_sets[right]) >= cfg.jaccard_threshold:
            union_find.union(left, right)

    clusters_by_root: dict[int, list[int]] = defaultdict(list)
    for index in range(len(records)):
        clusters_by_root[union_find.find(index)].append(index)

    removed_to_canonical: dict[str, str] = {}
    cluster_of: dict[str, str] = {}
    duplicate_clusters: list[list[str]] = []
    canonical_indices: set[int] = set()

    for indices in clusters_by_root.values():
        canonical_index = max(indices, key=lambda index: _canonical_key(records[index]))
        canonical_id = ids[canonical_index]
        canonical_indices.add(canonical_index)
        cluster_ids = sorted(ids[index] for index in indices)
        for index in indices:
            cluster_of[ids[index]] = canonical_id
            if index != canonical_index:
                removed_to_canonical[ids[index]] = canonical_id
        if len(indices) > 1:
            duplicate_clusters.append(cluster_ids)

    kept = [record for index, record in enumerate(records) if index in canonical_indices]

    output_groups: dict[str, list[str]] = defaultdict(list)
    for record in records:
        record_id = str(record.get("id", ""))
        seen_hashes: set[str] = set()
        for text in assistant_texts(record):
            output_hash = hashlib.sha256(normalize_for_comparison(text).encode("utf-8")).hexdigest()
            if output_hash not in seen_hashes:
                output_groups[output_hash].append(record_id)
                seen_hashes.add(output_hash)
    output_duplicate_groups = {
        output_hash: sorted(group) for output_hash, group in output_groups.items() if len(group) > 1
    }

    stats = {
        "total": len(records),
        "kept": len(kept),
        "removed": len(removed_to_canonical),
        "duplicate_clusters": len(duplicate_clusters),
        "output_duplicate_groups": len(output_duplicate_groups),
    }
    return DedupResult(
        kept=kept,
        removed_to_canonical=removed_to_canonical,
        cluster_of=cluster_of,
        duplicate_clusters=sorted(duplicate_clusters),
        output_duplicate_groups=output_duplicate_groups,
        stats=stats,
    )
