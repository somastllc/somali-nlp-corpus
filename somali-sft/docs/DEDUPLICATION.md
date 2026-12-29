# Deduplication

The deduplication module combines exact hashing, near-duplicate detection, and canonical
selection.

## Layers

1. **Exact duplicates** — SHA-256 of normalized canonical conversation text.
2. **Near duplicates** — word 3-gram shingles, MinHash + LSH candidate generation, and
   exact Jaccard verification.
3. **Output duplicate report** — hashes assistant outputs to flag repeated answers across
   different prompts. These are reported for review but are not automatically removed.
4. **Cluster grouping** — duplicate clusters are retained in split grouping so duplicates
   cannot leak across train, validation, and test.

## Default parameters

Configured in `../configs/splits.json`:

- `shingle_k`: 3
- `k_hashes`: 64
- `bands`: 16
- `rows`: 4
- `jaccard_threshold`: 0.80
- `seed`: 0

These are initial values, not tuned claims. They should be calibrated against the real
pilot.

## Canonical selection

Within a duplicate cluster, the canonical record is selected deterministically by:

1. provenance preference: original > third_party > translated > synthetic;
2. verification preference: human_reviewed > automated_checked > unverified;
3. longer canonical text;
4. record ID tie-break.

Removed records are mapped to their canonical record in reports; nothing is silently
discarded from audit output.
