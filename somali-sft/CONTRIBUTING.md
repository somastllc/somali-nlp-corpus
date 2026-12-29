# Contributing to Somali-SFT

Read the repository-level [CONTRIBUTING.md](../CONTRIBUTING.md) first.

## Before implementation or a large change

Open an issue describing the proposed source, schema change, taxonomy change, or workflow
change. Wait for maintainer feedback before opening a pull request. Do not create another
repository, publish external artifacts, or submit a PR without authorization.

## What to contribute

1. **Original Somali examples** — natural, useful instruction-response or multi-turn
   conversations.
2. **Source proposals** — a new source must include its access method, license, attribution
   requirements, content domain, and redistribution clearance.
3. **Translation contributions** — source text, source language, target language, method,
   tool/model if applicable, source license, derivative license, and review status.
4. **Tooling and documentation fixes** — keep changes focused and covered by tests.

## Data rules

- Never fabricate examples, provenance, contributor identity, licenses, or quality metrics.
- Never mark a record `human_reviewed` unless an actual human review occurred.
- Do not infer dialect automatically. Use `maxaa_tiri`, `maay`, or `unknown`.
- Use the separate `register` field for `standard`, `colloquial`, `mixed`, or `unknown`;
  do not treat Standard Somali as a dialect.
- Do not add third-party data without confirming redistribution permission and preserving
  attribution.
- Do not include personal or sensitive information without a clear lawful basis and review.
- Keep pretraining corpus records out of `somali-sft/` and SFT records out of pretraining
  data paths.

## Local checks

```bash
cd somali-sft
python -m pip install -e ".[dev]"
ruff check .
ruff format --check .
pytest
```

## Review workflow

Automated checks are advisory and structural. Human linguistic, factual, response-quality,
translation, and safety review are separate recorded actions documented in
[docs/HUMAN_REVIEW.md](docs/HUMAN_REVIEW.md).
