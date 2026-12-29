# Provenance and Licensing Policy

## Principles

1. Original contributions are proposed under `CC-BY-4.0`.
2. Third-party records preserve original licenses and attribution.
3. Translated records document source, method, and derivative licensing.
4. Sources with unclear redistribution permissions are quarantined.
5. Dataset licensing is separate from software licensing.
6. Nothing is exported without an approved source registry entry matching the record.

## Registries

`configs/sources.json` tracks source identity, URL, origin type, license, attribution
requirements, redistribution status (`approved`, `pending`, `rejected`), and notes.

`configs/licenses.json` tracks allowed SPDX identifiers, URLs, release tiers (`open`,
`non_commercial`), and attribution requirements. Unknown licenses are rejected, never
defaulted to an open tier.

## Validation rules

- The record `source_id` must exist and have `redistribution_status: approved`.
- The record `license` must exist in the license registry.
- Non-translated records must match their source registry license.
- Translated records must match their translation derivative license, and their
  translation source license must match the source registry license.
- Attribution is required when either the source or license requires it.
- Human-reviewed status requires review scope and timestamp.

## Code licensing

The existing repository has no root `LICENSE`. `somali-sft/LICENSE` is a data-scope notice
for original dataset contributions only. Software code licensing remains a separate
maintainer decision.
