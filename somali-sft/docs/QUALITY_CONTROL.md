# Quality Control

Automated checks and human review are separate and must not be conflated.

## Automated checks

Implemented or planned checks cover:

- JSON Schema validation and semantic role/structure rules.
- Empty, whitespace-only, and malformed record checks.
- Replacement-character and control-character checks.
- Category/taxonomy validation and schema compatibility.
- Provenance, source registry, license registry, attribution, and timestamp validation.
- Translation metadata completeness and direction validation.
- Advisory Somali script, stopword-signal, placeholder, and repetition heuristics.
- Advisory translation length-ratio, identical-source/target, and placeholder heuristics.
- Exact and near-duplicate detection.
- Duplicate/group leakage checks during splitting.
- Statistics and checksum generation from actual data.

## Automated limit

Automated language and translation checks are heuristic. They do not guarantee Somali
fluency, grammar, translation fidelity, factual correctness, or safety. Advisory warnings
require review; they are not linguistic verification.

## Human review

Human review is tracked separately in `verification` and documented in
[HUMAN_REVIEW.md](HUMAN_REVIEW.md). A record is marked `human_reviewed` only after an
actual review with recorded scope and timestamp.

## Quarantine and reports

Validation failures and advisory errors prevent `run` from exporting a dataset. Future
bulk-ingest workflows should write rejected/quarantined records to sidecars with reasons
rather than dropping them silently. All reports are generated from actual inputs; no
fabricated counts or quality metrics are permitted.
