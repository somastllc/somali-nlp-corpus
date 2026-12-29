"""Configuration and path helpers for Somali-SFT."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCHEMA_DIR = PACKAGE_ROOT / "schema"
DEFAULT_CONFIG_DIR = PACKAGE_ROOT / "configs"


def load_json(path: str | Path) -> Any:
    """Load a UTF-8 JSON document."""
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_taxonomy(config_dir: str | Path = DEFAULT_CONFIG_DIR) -> dict[str, dict[str, Any]]:
    data = load_json(Path(config_dir) / "taxonomy.json")
    return {entry["slug"]: entry for entry in data["categories"]}


def load_licenses(config_dir: str | Path = DEFAULT_CONFIG_DIR) -> dict[str, dict[str, Any]]:
    data = load_json(Path(config_dir) / "licenses.json")
    return data["licenses"]


def load_sources(config_dir: str | Path = DEFAULT_CONFIG_DIR) -> dict[str, dict[str, Any]]:
    data = load_json(Path(config_dir) / "sources.json")
    return data["sources"]


def load_split_config(config_dir: str | Path = DEFAULT_CONFIG_DIR) -> dict[str, Any]:
    return load_json(Path(config_dir) / "splits.json")


def load_stopwords(config_dir: str | Path = DEFAULT_CONFIG_DIR) -> set[str]:
    path = Path(config_dir) / "somali_stopwords.txt"
    if not path.exists():
        return set()
    return {
        line.strip().lower()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }
