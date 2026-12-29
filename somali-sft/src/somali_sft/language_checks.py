
"""
Advisory Somali language quality checks.

These checks provide preliminary, rule-based assessments of Somali text
to identify potential language inconsistencies and quality issues.
They support dataset validation by offering indicative feedback on
linguistic fluency, grammatical patterns, and text quality.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import DEFAULT_CONFIG_DIR, load_stopwords

CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
LATIN_LETTERS = re.compile(r"[A-Za-z\u00c0-\u024f]")
WORD_RE = re.compile(r"[A-Za-z\u00c0-\u024f']+")
PLACEHOLDER_VALUES = {"nan", "null", "none", "todo", "tbd", "lorem ipsum", "n/a", "..."}


@dataclass(frozen=True)
class QualityFlag:
    code: str
    severity: str
    message: str
    scope: str = "record"

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "scope": self.scope,
        }


def record_texts(record: dict[str, Any]) -> list[str]:
    if record.get("schema_type") == "conversation":
        messages = record.get("messages")
        if isinstance(messages, list):
            return [
                message["content"]
                for message in messages
                if isinstance(message, dict) and isinstance(message.get("content"), str)
            ]
        return []
    return [
        record[field_name]
        for field_name in ("system", "instruction", "input", "output")
        if isinstance(record.get(field_name), str) and record.get(field_name)
    ]


def output_texts(record: dict[str, Any]) -> list[str]:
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


def _latin_ratio(text: str) -> float:
    non_space = [char for char in text if not char.isspace()]
    if not non_space:
        return 0.0
    latin = sum(1 for char in non_space if LATIN_LETTERS.match(char))
    return latin / len(non_space)


def _max_word_run(words: list[str]) -> int:
    longest = 0
    current = 0
    previous = None
    for word in words:
        if word == previous:
            current += 1
        else:
            current = 1
            previous = word
        longest = max(longest, current)
    return longest


def advisory_somali_checks(
    record: dict[str, Any],
    stopwords: set[str] | None = None,
    *,
    config_dir: str | Path = DEFAULT_CONFIG_DIR,
) -> list[QualityFlag]:
    flags: list[QualityFlag] = []
    texts = record_texts(record)
    outputs = output_texts(record)
    stopword_set = stopwords if stopwords is not None else load_stopwords(config_dir)

    if any("\ufffd" in text for text in texts):
        flags.append(
            QualityFlag(
                "replacement_character", "error", "text contains U+FFFD replacement characters"
            )
        )

    if any(CONTROL_CHARS.search(text) for text in texts):
        flags.append(
            QualityFlag("control_character", "error", "text contains disallowed control characters")
        )

    for text in outputs:
        if text.strip().lower() in PLACEHOLDER_VALUES:
            flags.append(QualityFlag("placeholder_text", "error", "output is a placeholder value"))
        if _latin_ratio(text) == 0.0:
            flags.append(
                QualityFlag("no_latin_letters", "warning", "output contains no Latin letters")
            )

    languages = record.get("languages")
    if isinstance(languages, list) and "so" in languages:
        for text in outputs:
            if len(WORD_RE.findall(text)) >= 5 and _latin_ratio(text) < 0.5:
                flags.append(
                    QualityFlag(
                        "low_latin_ratio", "warning", "Somali output has a low Latin-script ratio"
                    )
                )

    if stopword_set:
        for text in outputs:
            words = [word.lower() for word in WORD_RE.findall(text)]
            if len(words) >= 5:
                ratio = sum(1 for word in words if word in stopword_set) / len(words)
                if ratio < 0.02:
                    flags.append(
                        QualityFlag(
                            "low_somali_stopword_signal",
                            "warning",
                            "output has a low Somali stopword signal; review recommended",
                        )
                    )
            if _max_word_run(words) >= 5:
                flags.append(
                    QualityFlag(
                        "repeated_tokens", "warning", "output contains a long repeated word run"
                    )
                )

    return flags


def has_error_flags(flags: list[QualityFlag]) -> bool:
    return any(flag.severity == "error" for flag in flags)
