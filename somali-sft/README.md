# Somali-SFT

**Somali Supervised Fine-Tuning & Instruction-Tuning Dataset**

A curated, quality-controlled, model-independent Somali instruction-following dataset
designed to support supervised fine-tuning, conversational systems, and future Somali NLP
research.

This subproject is part of the existing
[Somali NLP Corpus](https://github.com/somastllc/somali-nlp-corpus) repository. It is
independent from the pretraining corpus: SFT records are structured JSON objects and must
never be mixed into the plain-text pretraining pipeline or data paths.

## Current status

This directory currently contains dataset infrastructure only:

- JSON Schemas for instruction-response and multi-turn conversation records.
- Taxonomy, license, source, and split configuration files.
- Validation, advisory checks, deduplication, splitting, statistics, and export tooling.
- Unit tests and documentation.

No dataset records have been collected or included yet. The pilot will begin only after
the contribution workflow and review capacity are approved and measured.

## Scope

In scope:

- Instruction-response examples.
- Multi-turn conversations.
- Question answering, explanations, reasoning, mathematics, summarization, reading
  comprehension, translation, writing, grammar, classification, information extraction,
  technical explanations, and responsible AI/safety tasks.
- Somali-only and multilingual examples with explicit language metadata.
- JSONL and Parquet exports.

Out of scope:

- Model-specific prompt formats or conversion.
- Model tokenizers, chat templates, or loss masking.
- Model training, fine-tuning, evaluation, benchmarking, inference, or deployment.
- Publishing a Hugging Face dataset.

## Layout

```text
somali-sft/
├── schema/       JSON Schema definitions
├── configs/      Taxonomy, source, license, split, and stopword configs
├── src/          Python package
├── tests/        Unit and CLI tests
├── docs/         Design and contribution documentation
├── samples/      Real, licensed samples only after approval
└── data/         Local data artifacts (gitignored)
```

## Quick start

Requires Python 3.11+.

```bash
cd somali-sft
python -m pip install -e ".[dev]"
pytest
ruff check .
ruff format --check .
```

Run the CLI from the repository root:

```bash
somali-sft --help
somali-sft validate path/to/records.jsonl --report validation_report.json
somali-sft stats path/to/records.jsonl
somali-sft deduplicate path/to/records.jsonl --output-dir /tmp/somali-sft-dedup
somali-sft split path/to/records.jsonl --output-dir /tmp/somali-sft-split
somali-sft run path/to/records.jsonl --output-dir /tmp/somali-sft-export
```

`run` validates records, runs advisory checks, deduplicates, creates deterministic splits,
and writes JSONL, Parquet, statistics, and checksums. It fails rather than silently
exporting schema-invalid records or advisory-error records.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Schemas](docs/SCHEMAS.md)
- [Taxonomy](docs/TAXONOMY.md)
- [Provenance and licensing](docs/PROVENANCE_LICENSING.md)
- [Quality control](docs/QUALITY_CONTROL.md)
- [Human review](docs/HUMAN_REVIEW.md)
- [Deduplication](docs/DEDUPLICATION.md)
- [Splits](docs/SPLITS.md)
- [Pilot plan](docs/PILOT_PLAN.md)
- [Roadmap](docs/ROADMAP.md)

## Licensing

Original human-authored dataset contributions are proposed under `CC-BY-4.0`. Third-party
records retain their original licenses and attribution. Translated records must document
source, translation method, source license, and derivative license. Unclear sources are
quarantined.

See [LICENSE](LICENSE) for the data-license notice. Software licensing is separate; the
repository currently has no root software license.

## Quality-control boundary

Automated checks validate structure, metadata, provenance, licensing, and heuristic
language/translation risks. They do **not** guarantee Somali fluency, grammatical
correctness, translation fidelity, or factual accuracy. Human review is tracked separately
and may only be claimed when it actually occurs.
