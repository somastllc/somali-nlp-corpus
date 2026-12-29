# Architecture

## Integration boundary

Somali-SFT is an independent Python subproject under `somali-sft/`.

- Existing Rust crates and the pretraining pipeline remain unchanged.
- SFT records never enter the pretraining `data/` directories or final Parquet release.
- SFT taxonomy, source registry, and license registry live under `somali-sft/configs/`.
- Root-level integration is limited to a README link, CONTRIBUTING link, ignore rules, and
  an independent CI job.

## Data flow

```text
raw contributions
  -> schema + semantic + provenance/license validation
  -> advisory language and translation checks
  -> exact/near deduplication
  -> grouped, category-stratified splitting
  -> JSONL + Parquet export
  -> statistics, manifest, checksums
```

All generated data artifacts stay in gitignored local directories until a separate release
decision is approved.

## Components

| Module | Responsibility |
|---|---|
| `config.py` | Load repository configs and stopwords |
| `validate.py` | JSON Schema, semantic, provenance, and licensing validation |
| `language_checks.py` | Advisory Somali language sanity checks |
| `translation_checks.py` | Advisory translation metadata and heuristic checks |
| `dedup.py` | Exact/near-duplicate clustering and reports |
| `split.py` | Deterministic grouped and stratified splits |
| `stats.py` | Statistics calculated from actual records |
| `export.py` | JSONL, Parquet, checksums, and manifests |
| `cli.py` | Command-line interface |

## Deliberate exclusions

No model-specific prompt conversion, tokenizer integration, chat template, loss masking,
training, evaluation, benchmarking, inference, or deployment code is part of this project.
