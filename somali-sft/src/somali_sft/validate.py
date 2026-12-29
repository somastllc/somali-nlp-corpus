"""Schema, semantic, provenance, and licensing validation for Somali-SFT."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

from .config import (
    DEFAULT_CONFIG_DIR,
    DEFAULT_SCHEMA_DIR,
    load_json,
    load_licenses,
    load_sources,
    load_taxonomy,
)

TRANSLATION_CATEGORIES = {
    "somali_to_english_translation": ("so", "en"),
    "english_to_somali_translation": ("en", "so"),
}
TRANSLATED_METHODS = {"human_translated", "machine_translated"}


@dataclass(frozen=True)
class ValidationIssue:
    level: str
    code: str
    message: str
    path: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "level": self.level,
            "code": self.code,
            "message": self.message,
            "path": self.path,
        }


@dataclass
class ValidationResult:
    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return not any(issue.level == "error" for issue in self.issues)

    def add(self, code: str, message: str, path: str | None = None, level: str = "error") -> None:
        self.issues.append(ValidationIssue(level=level, code=code, message=message, path=path))


@dataclass
class BatchValidationResult:
    total: int
    valid_count: int
    invalid_count: int
    duplicate_ids: list[str]
    records: list[dict[str, Any]]

    @property
    def valid(self) -> bool:
        return self.invalid_count == 0 and not self.duplicate_ids

    def to_dict(self) -> dict[str, Any]:
        return {
            "total": self.total,
            "valid_count": self.valid_count,
            "invalid_count": self.invalid_count,
            "duplicate_ids": self.duplicate_ids,
            "valid": self.valid,
            "records": self.records,
        }


def is_rfc3339(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None


def _path_string(path: Any) -> str | None:
    parts = [str(part) for part in path]
    return ".".join(parts) if parts else None


class SomaliSFTValidator:
    """Validate records against schemas and repository policy configs."""

    def __init__(
        self,
        schema_dir: str | Path | None = None,
        config_dir: str | Path | None = None,
        *,
        licenses: dict[str, dict[str, Any]] | None = None,
        sources: dict[str, dict[str, Any]] | None = None,
        taxonomy: dict[str, dict[str, Any]] | None = None,
    ) -> None:
        schema_path = Path(schema_dir) if schema_dir else DEFAULT_SCHEMA_DIR
        config_path = Path(config_dir) if config_dir else DEFAULT_CONFIG_DIR

        self.categories = taxonomy if taxonomy is not None else load_taxonomy(config_path)
        self.licenses = licenses if licenses is not None else load_licenses(config_path)
        self.sources = sources if sources is not None else load_sources(config_path)

        common = load_json(schema_path / "common.schema.json")
        common_resource = Resource.from_contents(common, default_specification=DRAFT202012)
        registry = Registry().with_resource(common["$id"], common_resource)

        self._validators = {
            "instruction_response": Draft202012Validator(
                load_json(schema_path / "instruction_response.schema.json"),
                registry=registry,
                format_checker=FormatChecker(),
            ),
            "conversation": Draft202012Validator(
                load_json(schema_path / "conversation.schema.json"),
                registry=registry,
                format_checker=FormatChecker(),
            ),
        }

    def validate_record(self, record: Any) -> ValidationResult:
        result = ValidationResult()
        if not isinstance(record, dict):
            result.add("record_type", "record must be a JSON object")
            return result

        schema_type = record.get("schema_type")
        if schema_type not in self._validators:
            result.add(
                "schema_type",
                "schema_type must be 'instruction_response' or 'conversation'",
                "schema_type",
            )
        else:
            validator = self._validators[schema_type]
            errors = sorted(
                validator.iter_errors(record),
                key=lambda error: tuple(str(part) for part in error.absolute_path),
            )
            for error in errors:
                result.add(
                    "schema_violation",
                    error.message,
                    _path_string(error.absolute_path),
                )

        self._semantic_checks(record, result)
        return result

    def validate_records(self, records: list[Any]) -> BatchValidationResult:
        seen: Counter[str] = Counter()
        results: list[dict[str, Any]] = []
        valid_count = 0
        invalid_count = 0

        for index, record in enumerate(records):
            validation = self.validate_record(record)
            record_id = record.get("id") if isinstance(record, dict) else None
            if isinstance(record_id, str) and record_id:
                seen[record_id] += 1
            if validation.valid:
                valid_count += 1
            else:
                invalid_count += 1
            results.append(
                {
                    "index": index,
                    "id": record_id,
                    "valid": validation.valid,
                    "issues": [issue.to_dict() for issue in validation.issues],
                }
            )

        duplicate_ids = sorted(record_id for record_id, count in seen.items() if count > 1)
        return BatchValidationResult(
            total=len(records),
            valid_count=valid_count,
            invalid_count=invalid_count,
            duplicate_ids=duplicate_ids,
            records=results,
        )

    def _semantic_checks(self, record: dict[str, Any], result: ValidationResult) -> None:
        schema_type = record.get("schema_type")
        self._content_checks(record, result)
        self._category_checks(record, schema_type, result)
        self._translation_checks(record, result)
        self._provenance_checks(record, result)
        self._verification_checks(record, result)

    def _content_checks(self, record: dict[str, Any], result: ValidationResult) -> None:
        if record.get("schema_type") == "instruction_response":
            for field_name in ("instruction", "output", "system"):
                value = record.get(field_name)
                if isinstance(value, str) and field_name in record and not value.strip():
                    result.add(
                        "empty_field", f"{field_name} must not be empty or whitespace", field_name
                    )
        elif record.get("schema_type") == "conversation":
            messages = record.get("messages")
            if not isinstance(messages, list) or not messages:
                return
            for index, message in enumerate(messages):
                if not isinstance(message, dict):
                    continue
                content = message.get("content")
                if isinstance(content, str) and not content.strip():
                    result.add(
                        "empty_field",
                        "message content must not be empty or whitespace",
                        f"messages.{index}.content",
                    )
            roles = [message.get("role") for message in messages if isinstance(message, dict)]
            if not all(isinstance(role, str) for role in roles):
                return
            body = roles[1:] if roles and roles[0] == "system" else roles
            if not body:
                result.add(
                    "conversation_structure", "conversation has no user/assistant turns", "messages"
                )
                return
            if body[0] != "user":
                result.add(
                    "conversation_structure",
                    "conversation must start with a user message",
                    "messages",
                )
            expected_roles = [
                "user" if index % 2 == 0 else "assistant" for index in range(len(body))
            ]
            if body != expected_roles:
                result.add(
                    "conversation_structure",
                    "roles must alternate user/assistant after the optional system message",
                    "messages",
                )
            if body[-1] != "assistant":
                result.add(
                    "conversation_structure",
                    "conversation must end with an assistant message",
                    "messages",
                )
            if body.count("user") < 1 or body.count("assistant") < 1:
                result.add(
                    "conversation_structure",
                    "conversation needs at least one user and one assistant turn",
                    "messages",
                )

    def _category_checks(
        self, record: dict[str, Any], schema_type: Any, result: ValidationResult
    ) -> None:
        category = record.get("task_category")
        if not isinstance(category, str):
            return
        entry = self.categories.get(category)
        if entry is None:
            result.add("unknown_category", f"unknown task_category: {category}", "task_category")
            return
        allowed = entry.get("allowed_schema_types")
        if isinstance(allowed, list) and schema_type not in allowed:
            result.add(
                "category_schema_mismatch",
                f"{category} does not allow schema_type {schema_type!r}",
                "schema_type",
            )
        if category == "multi_turn_conversation" and schema_type == "conversation":
            messages = record.get("messages")
            if isinstance(messages, list):
                roles = [m.get("role") for m in messages if isinstance(m, dict)]
                if roles.count("user") < 2 or roles.count("assistant") < 2:
                    result.add(
                        "multi_turn_requires_two_exchanges",
                        "multi_turn_conversation requires at least two user/assistant exchanges",
                        "messages",
                    )

    def _translation_checks(self, record: dict[str, Any], result: ValidationResult) -> None:
        category = record.get("task_category")
        origin = (
            record.get("provenance", {}).get("origin")
            if isinstance(record.get("provenance"), dict)
            else None
        )
        authoring_method = record.get("authoring_method")
        translation = record.get("translation")
        category_direction = (
            TRANSLATION_CATEGORIES.get(category) if isinstance(category, str) else None
        )
        needs_translation = (
            category_direction is not None
            or authoring_method in TRANSLATED_METHODS
            or origin == "translated"
        )

        if origin == "original" and authoring_method != "human_authored":
            result.add(
                "origin_method_mismatch",
                "origin 'original' requires human_authored",
                "authoring_method",
            )
        if origin == "synthetic" and authoring_method != "synthetic_generated":
            result.add(
                "origin_method_mismatch",
                "origin 'synthetic' requires synthetic_generated",
                "authoring_method",
            )
        if origin == "translated" and authoring_method not in TRANSLATED_METHODS:
            result.add(
                "origin_method_mismatch",
                "origin 'translated' requires a translated authoring_method",
                "authoring_method",
            )
        if authoring_method in TRANSLATED_METHODS and origin != "translated":
            result.add(
                "origin_method_mismatch",
                "translated authoring_method requires origin 'translated'",
                "provenance.origin",
            )

        if needs_translation and not isinstance(translation, dict):
            result.add(
                "translation_metadata_required", "translation metadata is required", "translation"
            )
            return

        if not isinstance(translation, dict):
            return

        source_language = translation.get("source_language")
        target_language = translation.get("target_language")
        languages = record.get("languages")
        if isinstance(languages, list):
            for label, value in (
                ("source_language", source_language),
                ("target_language", target_language),
            ):
                if isinstance(value, str) and value not in languages:
                    result.add(
                        "translation_language_mismatch",
                        f"languages must include translation {label} {value!r}",
                        f"translation.{label}",
                    )

        if category_direction is not None:
            expected_source, expected_target = category_direction
            if source_language != expected_source or target_language != expected_target:
                result.add(
                    "translation_direction_mismatch",
                    f"{category} requires {expected_source}->{expected_target}",
                    "translation",
                )

        method = translation.get("method")
        if authoring_method == "human_translated" and method != "human":
            result.add(
                "translation_method_mismatch",
                "human_translated requires translation.method 'human'",
                "translation.method",
            )
        if authoring_method == "machine_translated" and method == "human":
            result.add(
                "translation_method_mismatch",
                "machine_translated cannot use translation.method 'human'",
                "translation.method",
            )

        source_license = translation.get("source_license")
        derivative_license = translation.get("derivative_license")
        for field_name, value in (
            ("source_license", source_license),
            ("derivative_license", derivative_license),
        ):
            if isinstance(value, str) and value not in self.licenses:
                result.add(
                    "unknown_license",
                    f"{field_name} {value!r} is not in the license registry",
                    f"translation.{field_name}",
                )
        if isinstance(derivative_license, str) and record.get("license") != derivative_license:
            result.add(
                "license_source_mismatch",
                "record license must match translation.derivative_license",
                "license",
            )

    def _provenance_checks(self, record: dict[str, Any], result: ValidationResult) -> None:
        provenance = record.get("provenance")
        if not isinstance(provenance, dict):
            return
        collected_at = provenance.get("collected_at")
        if isinstance(collected_at, str) and not is_rfc3339(collected_at):
            result.add(
                "invalid_timestamp",
                "collected_at must be an RFC 3339 timestamp with timezone",
                "provenance.collected_at",
            )

        license_id = record.get("license")
        license_entry = self.licenses.get(license_id) if isinstance(license_id, str) else None
        if license_entry is None:
            result.add(
                "unknown_license",
                f"license {license_id!r} is not in the license registry",
                "license",
            )

        source_id = provenance.get("source_id")
        source = self.sources.get(source_id) if isinstance(source_id, str) else None
        if source is None:
            result.add(
                "unknown_source",
                f"source_id {source_id!r} is not in the source registry",
                "provenance.source_id",
            )
            return
        if source.get("redistribution_status") != "approved":
            result.add(
                "source_not_approved",
                f"source {source_id!r} is not approved for redistribution",
                "provenance.source_id",
            )

        source_license = source.get("license")
        if source_license not in self.licenses:
            result.add(
                "unknown_license",
                f"source license {source_license!r} is not in the license registry",
                "provenance.source_id",
            )

        translation = record.get("translation")
        is_translated = isinstance(translation, dict)
        if is_translated:
            if translation.get("source_license") != source_license:
                result.add(
                    "license_source_mismatch",
                    "translation.source_license must match the source registry license",
                    "translation.source_license",
                )
        elif isinstance(source_license, str) and license_id != source_license:
            result.add(
                "license_source_mismatch",
                "record license must match the source registry license",
                "license",
            )

        requires_attribution = bool(source.get("attribution_required")) or bool(
            (license_entry or {}).get("requires_attribution")
        )
        attribution = record.get("attribution")
        if requires_attribution and (not isinstance(attribution, str) or not attribution.strip()):
            result.add(
                "attribution_required",
                "attribution is required for this source/license",
                "attribution",
            )

    def _verification_checks(self, record: dict[str, Any], result: ValidationResult) -> None:
        verification = record.get("verification")
        if not isinstance(verification, dict):
            return
        status = verification.get("status")
        scope = verification.get("review_scope")
        reviewed_at = verification.get("reviewed_at")
        if status == "human_reviewed":
            if not isinstance(scope, list) or not scope:
                result.add(
                    "human_review_incomplete",
                    "human_reviewed requires non-empty review_scope",
                    "verification.review_scope",
                )
            if not is_rfc3339(reviewed_at):
                result.add(
                    "invalid_timestamp",
                    "human_reviewed requires a valid reviewed_at timestamp",
                    "verification.reviewed_at",
                )
        elif scope is not None or reviewed_at is not None:
            result.add(
                "review_metadata_without_human_review",
                "review_scope/reviewed_at are only valid when status is human_reviewed",
                "verification",
            )
