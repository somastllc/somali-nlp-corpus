# Splits

## Defaults

- `90% train / 5% validation / 5% test`
- Seed: `42` (configurable)
- Splitting happens after validation, advisory checks, review, and deduplication.
- Groups are kept together using deduplication clusters and provenance grouping
  (`meta.group_id` or `source_id:source_record_id` fallback).

## Determinism

Groups are ordered by `sha256(f"{seed}:{group_id}")` and assigned greedily toward
per-category target counts. Categories are stratified independently.

## Small-dataset behavior

The pilot size depends on real collection and review capacity. Target counts guarantee
non-empty validation and test splits when a category has at least three records. For very
small categories, reported ratios may differ from nominal targets; the actual counts are
recorded in the manifest and stats.

If the real pilot is too small for meaningful evaluation, document the limitation rather
than claiming statistical representativeness.

## Manifest

`run` and `split` write:

- `splits/train.jsonl` and `splits/train.parquet`
- `splits/validation.jsonl` and `splits/validation.parquet`
- `splits/test.jsonl` and `splits/test.parquet`
- `stats.json` with counts by split, category, dialect, register, language, source,
  license, authoring method, and verification status
- `manifest.json` with seed, ratios, split counts, category targets, and SHA-256 checksums

## Leakage prevention

The pipeline groups by deduplication cluster before splitting and validates split
determinism in tests. A separate cross-split duplicate check should be run on actual pilot
data before release.
