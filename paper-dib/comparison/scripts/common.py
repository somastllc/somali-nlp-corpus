"""Shared paths and readers for the SomaliWeb v1 comparison experiments.

Ours:   Somali NLP Corpus release v1.0.0 (paper/audit/data, the files on Hugging Face).
Theirs: SomaliWeb v1 (khaledyusuf44/somaliweb-v1, revision 9af60e94), downloaded into
        $SOMALIWEB_DIR/hf (default: ../somaliweb-v1-ext next to this repository).
        Their code: somaliweb-v1 repository, commit 17aec90c.
Only their data and tokenizer files are read; none of their code is run.
Paths can be overridden with the environment variables named below.
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re

import pyarrow.parquet as pq

REPO = pathlib.Path(__file__).resolve().parents[3]
EXT = pathlib.Path(os.environ.get("SOMALIWEB_DIR", REPO.parent / "somaliweb-v1-ext"))
OURS = pathlib.Path(os.environ.get("SOMALI_NLP_DATA", REPO / "paper/audit/data/data"))
THEIRS = EXT / "hf"
HPLT_RAW = EXT / "hplt_raw/som_Latn"
FLORES = pathlib.Path(os.environ.get("FLORES_DIR", REPO / "paper/lid_benchmark/data"))
OUR_TOKENIZER = REPO / "tokenizer/somali-bpe-v2.json"
COMP = REPO / "paper-dib/comparison"
RESULTS = COMP / "results"
RESULTS.mkdir(parents=True, exist_ok=True)

SENTENCE_SOURCES = {"nllb", "mt560", "opus"}


def our_files():
    return sorted((OURS / "open").glob("*.parquet")) + sorted((OURS / "non-commercial").glob("*.parquet"))


def their_files(train_only: bool = False):
    fs = sorted(THEIRS.glob("train-*.parquet"))
    return fs if train_only else fs + [THEIRS / "validation.parquet"]


def iter_batches(files, columns, batch_size=20_000):
    """Yield dicts of column -> list, batch by batch."""
    for f in files:
        pf = pq.ParquetFile(f)
        for b in pf.iter_batches(batch_size=batch_size, columns=columns):
            yield b.to_pydict()


def flores(split: str = "devtest", lang: str = "som_Latn") -> list[str]:
    with open(FLORES / split / f"{lang}.jsonl", encoding="utf-8") as fh:
        return [json.loads(line)["text"] for line in fh if line.strip()]


_WS = re.compile(r"\s+")


def norm_hash(text: str) -> str:
    """SomaliWeb v1's exact-dedup key: lowercase + whitespace collapse, SHA-256 (20 hex)."""
    return hashlib.sha256(_WS.sub(" ", text.lower()).strip().encode("utf-8")).hexdigest()[:20]


def stable_unit(key: str) -> float:
    """Deterministic number in [0, 1) from a string (for seeded sampling)."""
    return int.from_bytes(hashlib.blake2b(key.encode("utf-8"), digest_size=8).digest(), "big") / 2**64


def save(name: str, obj) -> None:
    (RESULTS / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
