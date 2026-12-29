"""
Advisory translation quality checks.

These checks assess structural consistency and potential translation
issues using rule-based heuristics. Human bilingual review provides
additional linguistic evaluation and translation-quality assurance.
"""

from __future__ import annotations

import re
from typing import Any

from .language_checks import PLACEHOLDER_VALUES, QualityFlag

TRANSLATION_DIRECTIONS = {
    "somali_to_english_translation": ("so", "en"),
    "english_to_somali_translation": ("en", "so"),
}
WHITESPACE = re.compile(r"\s+")


def _normalize(text: str) -> str:
    return WHITESPACE.sub(" ", text.lower()).strip()


def _translation_texts(record: dict[str, Any]) -> tuple[str, str]:
    if record.get("schema_type") == "conversation":
        messages = record.get("messages")
        if not isinstance(messages, list):
            return "", ""
        source_parts = [
            message["content"]
            for message in messages
            if isinstance(message, dict)
            and message.get("role") in {"system", "user"}
            and isinstance(message.get("content"), str)
        ]
        target_parts = [
            message["content"]
            for message in messages
            if isinstance(message, dict)
            and message.get("role") == "assistant"
            and isinstance(message.get("content"), str)
        ]
        return "\n".join(source_parts), "\n".join(target_parts)
    instruction = record.get("instruction") if isinstance(record.get("instruction"), str) else ""
    input_text = record.get("input") if isinstance(record.get("input"), str) else ""
    source = f"{instruction}\n{input_text}".strip()
    target = record.get("output") if isinstance(record.get("output"), str) else ""
    return source, target


def advisory_translation_checks(record: dict[str, Any]) -> list[QualityFlag]:
    flags: list[QualityFlag] = []
    category = record.get("task_category")
    translation = record.get("translation")
    expected_direction = TRANSLATION_DIRECTIONS.get(category) if isinstance(category, str) else None

    if expected_direction is not None and not isinstance(translation, dict):
        flags.append(
            QualityFlag(
                "translation_metadata_missing",
                "error",
                "translation category lacks translation metadata",
            )
        )
        return flags

    if not isinstance(translation, dict):
        return flags

    source_language = translation.get("source_language")
    target_language = translation.get("target_language")
    if expected_direction is not None:
        expected_source, expected_target = expected_direction
        if source_language != expected_source or target_language != expected_target:
            flags.append(
                QualityFlag(
                    "translation_direction_mismatch",
                    "error",
                    f"expected direction {expected_source}->{expected_target}",
                )
            )

    source_text, target_text = _translation_texts(record)
    normalized_source = _normalize(source_text)
    normalized_target = _normalize(target_text)

    if normalized_target in PLACEHOLDER_VALUES or not normalized_target:
        flags.append(
            QualityFlag(
                "translation_placeholder", "error", "translation target is empty or placeholder"
            )
        )
        return flags

    if normalized_source and normalized_source == normalized_target:
        flags.append(
            QualityFlag(
                "translation_identical_source_target",
                "warning",
                "source and target text are identical after normalization",
            )
        )

    if len(normalized_source) >= 20:
        ratio = len(normalized_target) / len(normalized_source)
        if ratio < 0.2 or ratio > 5.0:
            flags.append(
                QualityFlag(
                    "translation_length_ratio_outlier",
                    "warning",
                    f"target/source character ratio is {ratio:.2f}; review recommended",
                )
            )

    return flags
