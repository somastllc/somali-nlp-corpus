"""Command-line interface for the Somali-SFT dataset tooling."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .config import load_split_config
from .dedup import DedupConfig, deduplicate
from .export import (
    read_jsonl,
    write_jsonl,
    write_manifest,
    write_parquet,
)
from .language_checks import advisory_somali_checks
from .split import SPLIT_NAMES, split_records
from .stats import compute_stats
from .translation_checks import advisory_translation_checks
from .validate import SomaliSFTValidator


def _write_json(path: str | Path, payload: Any) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")


def _print_json(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))


def _advisory_report(records: list[dict[str, Any]]) -> dict[str, Any]:
    records_with_flags: list[dict[str, Any]] = []
    error_count = 0
    warning_count = 0
    for index, record in enumerate(records):
        flags = advisory_somali_checks(record) + advisory_translation_checks(record)
        for flag in flags:
            if flag.severity == "error":
                error_count += 1
            elif flag.severity == "warning":
                warning_count += 1
        if flags:
            records_with_flags.append(
                {
                    "index": index,
                    "id": record.get("id"),
                    "flags": [flag.to_dict() for flag in flags],
                }
            )
    return {
        "error_count": error_count,
        "warning_count": warning_count,
        "records_with_flags": records_with_flags,
    }


def _write_split_outputs(
    output_dir: str | Path,
    splits: dict[str, list[dict[str, Any]]],
    *,
    seed: int,
    ratios: dict[str, float],
    extra_metadata: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    out = Path(output_dir)
    split_dir = out / "splits"
    split_dir.mkdir(parents=True, exist_ok=True)
    files: dict[str, str] = {}
    split_stats: dict[str, Any] = {}

    for name in SPLIT_NAMES:
        records = splits.get(name, [])
        jsonl_path = split_dir / f"{name}.jsonl"
        parquet_path = split_dir / f"{name}.parquet"
        write_jsonl(jsonl_path, records)
        write_parquet(parquet_path, records)
        files[f"splits/{name}.jsonl"] = str(jsonl_path)
        files[f"splits/{name}.parquet"] = str(parquet_path)
        split_stats[name] = compute_stats(records)

    stats_payload = {
        "total_records": sum(len(splits.get(name, [])) for name in SPLIT_NAMES),
        "splits": split_stats,
    }
    stats_path = out / "stats.json"
    _write_json(stats_path, stats_payload)
    files["stats.json"] = str(stats_path)

    metadata = {
        "seed": seed,
        "ratios": ratios,
        "split_counts": {name: len(splits.get(name, [])) for name in SPLIT_NAMES},
    }
    if extra_metadata:
        metadata.update(extra_metadata)
    manifest = write_manifest(out / "manifest.json", files, metadata)
    return stats_payload, manifest


def cmd_validate(args: argparse.Namespace) -> int:
    records = read_jsonl(args.input)
    report = SomaliSFTValidator().validate_records(records).to_dict()
    if args.report:
        _write_json(args.report, report)
    summary = {key: value for key, value in report.items() if key != "records"}
    _print_json(summary)
    if not report["valid"]:
        for entry in report["records"]:
            if not entry["valid"]:
                print(
                    f"invalid record at index {entry['index']} (id={entry['id']})", file=sys.stderr
                )
        return 1
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    records = read_jsonl(args.input)
    stats = compute_stats(records)
    if args.output:
        _write_json(args.output, stats)
    else:
        _print_json(stats)
    return 0


def cmd_deduplicate(args: argparse.Namespace) -> int:
    records = read_jsonl(args.input)
    config_data = load_split_config()["dedup"]
    result = deduplicate(records, DedupConfig.from_dict(config_data))
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    kept_path = out / "kept.jsonl"
    write_jsonl(kept_path, result.kept)
    report_path = out / "dedup_report.json"
    _write_json(report_path, result.to_report())
    write_manifest(
        out / "manifest.json",
        {"kept.jsonl": str(kept_path), "dedup_report.json": str(report_path)},
        {"dedup": result.stats},
    )
    _print_json(result.stats)
    return 0


def cmd_split(args: argparse.Namespace) -> int:
    records = read_jsonl(args.input)
    config_data = load_split_config()
    seed = args.seed if args.seed is not None else int(config_data["seed"])
    ratios = dict(config_data["ratios"])
    for name, value in (
        ("train", args.train_ratio),
        ("validation", args.validation_ratio),
        ("test", args.test_ratio),
    ):
        if value is not None:
            ratios[name] = value
    result = split_records(records, ratios=ratios, seed=seed)
    stats, _manifest = _write_split_outputs(
        args.output_dir,
        result.splits,
        seed=result.seed,
        ratios=result.ratios,
        extra_metadata={"category_targets": result.category_targets},
    )
    _print_json(
        {"split_counts": {name: len(result.splits[name]) for name in SPLIT_NAMES}, "stats": stats}
    )
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    records = read_jsonl(args.input)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)

    validation_report = SomaliSFTValidator().validate_records(records).to_dict()
    _write_json(out / "validation_report.json", validation_report)
    if not validation_report["valid"]:
        _print_json({key: value for key, value in validation_report.items() if key != "records"})
        return 1

    advisory_report = _advisory_report(records)
    _write_json(out / "advisory_report.json", advisory_report)
    if advisory_report["error_count"] > 0:
        _print_json(
            {
                "error_count": advisory_report["error_count"],
                "warning_count": advisory_report["warning_count"],
            }
        )
        return 1

    config_data = load_split_config()
    dedup_config = DedupConfig.from_dict(config_data["dedup"])
    dedup_result = deduplicate(records, dedup_config)
    _write_json(out / "dedup_report.json", dedup_result.to_report())

    seed = args.seed if args.seed is not None else int(config_data["seed"])
    ratios = dict(config_data["ratios"])
    for name, value in (
        ("train", args.train_ratio),
        ("validation", args.validation_ratio),
        ("test", args.test_ratio),
    ):
        if value is not None:
            ratios[name] = value

    split_result = split_records(
        dedup_result.kept,
        ratios=ratios,
        seed=seed,
        groups=dedup_result.cluster_of,
    )
    stats, _manifest = _write_split_outputs(
        out,
        split_result.splits,
        seed=split_result.seed,
        ratios=split_result.ratios,
        extra_metadata={
            "category_targets": split_result.category_targets,
            "input_records": len(records),
            "kept_records": len(dedup_result.kept),
            "dedup": dedup_result.stats,
            "advisory": {
                "error_count": advisory_report["error_count"],
                "warning_count": advisory_report["warning_count"],
            },
        },
    )
    _print_json(
        {
            "split_counts": {name: len(split_result.splits[name]) for name in SPLIT_NAMES},
            "dedup": dedup_result.stats,
            "stats": stats,
        }
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="somali-sft",
        description="Validate, deduplicate, split, and export Somali-SFT records.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_parser = subparsers.add_parser("validate", help="validate a JSONL file")
    validate_parser.add_argument("input", type=Path)
    validate_parser.add_argument("--report", type=Path)
    validate_parser.set_defaults(func=cmd_validate)

    stats_parser = subparsers.add_parser("stats", help="compute statistics for a JSONL file")
    stats_parser.add_argument("input", type=Path)
    stats_parser.add_argument("--output", type=Path)
    stats_parser.set_defaults(func=cmd_stats)

    dedup_parser = subparsers.add_parser("deduplicate", help="deduplicate a JSONL file")
    dedup_parser.add_argument("input", type=Path)
    dedup_parser.add_argument("--output-dir", type=Path, required=True)
    dedup_parser.set_defaults(func=cmd_deduplicate)

    split_parser = subparsers.add_parser(
        "split", help="split a JSONL file into train/validation/test"
    )
    split_parser.add_argument("input", type=Path)
    split_parser.add_argument("--output-dir", type=Path, required=True)
    split_parser.add_argument("--seed", type=int)
    split_parser.add_argument("--train-ratio", type=float)
    split_parser.add_argument("--validation-ratio", type=float)
    split_parser.add_argument("--test-ratio", type=float)
    split_parser.set_defaults(func=cmd_split)

    run_parser = subparsers.add_parser(
        "run", help="validate, check, deduplicate, split, and export a JSONL file"
    )
    run_parser.add_argument("input", type=Path)
    run_parser.add_argument("--output-dir", type=Path, required=True)
    run_parser.add_argument("--seed", type=int)
    run_parser.add_argument("--train-ratio", type=float)
    run_parser.add_argument("--validation-ratio", type=float)
    run_parser.add_argument("--test-ratio", type=float)
    run_parser.set_defaults(func=cmd_run)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
