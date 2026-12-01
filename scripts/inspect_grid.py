"""Inspect GRID esports data files (.json, .jsonl, .jsonl.zst, .csv).

Reads files incrementally so large compressed match logs can be explored
without exhausting memory.
"""

from __future__ import annotations

import argparse
from collections import Counter
import io
import json
from pathlib import Path
from typing import Any, Iterator

DATA_RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
SUPPORTED_EXTENSIONS = (".jsonl.zst", ".jsonl", ".json", ".csv")


def list_data_files(directory: Path = DATA_RAW_DIR) -> list[Path]:
    """Return supported GRID data files inside the given directory."""
    if not directory.exists():
        return []
    return sorted(
        path
        for path in directory.rglob("*")
        if path.is_file() and path.name.lower().endswith(SUPPORTED_EXTENSIONS)
    )


def iter_json_records(file_path: Path, max_records: int = 500) -> Iterator[dict[str, Any]]:
    """Yield parsed JSON objects from a .json, .jsonl, or .jsonl.zst file."""
    lower_name = file_path.name.lower()

    if lower_name.endswith(".jsonl.zst"):
        try:
            import zstandard as zstd
        except ImportError as exc:
            raise RuntimeError(
                "Reading .zst files requires 'zstandard'. Run: pip install zstandard"
            ) from exc

        with file_path.open("rb") as fh:
            dctx = zstd.ZstdDecompressor()
            with dctx.stream_reader(fh) as reader:
                text_stream = io.TextIOWrapper(reader, encoding="utf-8", errors="replace")
                yield from _iter_jsonl_lines(text_stream, max_records)
        return

    if lower_name.endswith(".jsonl"):
        with file_path.open("r", encoding="utf-8", errors="replace") as fh:
            yield from _iter_jsonl_lines(fh, max_records)
        return

    if lower_name.endswith(".json"):
        with file_path.open("r", encoding="utf-8", errors="replace") as fh:
            payload = json.load(fh)
        if isinstance(payload, list):
            for item in payload[:max_records]:
                if isinstance(item, dict):
                    yield item
        elif isinstance(payload, dict):
            yield payload


def _iter_jsonl_lines(stream: io.TextIOBase, max_records: int) -> Iterator[dict[str, Any]]:
    """Parse up to max_records non-empty JSON lines from a text stream."""
    count = 0
    for raw_line in stream:
        line = raw_line.strip()
        if not line:
            continue
        parsed = json.loads(line)
        if isinstance(parsed, dict):
            yield parsed
            count += 1
            if count >= max_records:
                break


def extract_event_name(record: dict[str, Any]) -> str:
    """Extract an event type/name from common GRID JSON shapes."""
    event = record.get("event")
    if isinstance(event, dict):
        for key in ("name", "type", "action"):
            if key in event:
                return str(event[key])
    for key in ("type", "eventType", "name", "action"):
        if key in record:
            return str(record[key])

    events = record.get("events")
    if isinstance(events, list) and events and isinstance(events[0], dict):
        return str(events[0].get("type") or events[0].get("name") or "nested_events")
    return "unknown"


def summarize_file(file_path: Path, max_records: int = 500) -> dict[str, Any]:
    """Inspect a GRID data file and return structural summary statistics."""
    if file_path.suffix.lower() == ".csv":
        with file_path.open("r", encoding="utf-8", errors="replace") as fh:
            lines = [fh.readline().strip() for _ in range(5)]
        return {
            "file": str(file_path),
            "format": "csv",
            "preview_lines": [line for line in lines if line],
        }

    top_keys: Counter[str] = Counter()
    event_names: Counter[str] = Counter()
    sample_record: dict[str, Any] | None = None
    total = 0

    for record in iter_json_records(file_path, max_records=max_records):
        total += 1
        if sample_record is None:
            sample_record = record
        top_keys.update(record.keys())
        event_names.update([extract_event_name(record)])

    return {
        "file": str(file_path),
        "format": "json/jsonl",
        "records_sampled": total,
        "top_level_keys": dict(top_keys.most_common(20)),
        "event_types": dict(event_names.most_common(25)),
        "sample_record": sample_record,
    }


def main() -> None:
    """CLI entrypoint for inspecting local GRID files."""
    parser = argparse.ArgumentParser(description="Inspect GRID esports files in data/raw/")
    parser.add_argument(
        "path",
        nargs="?",
        type=Path,
        help="Optional path to a specific file. Defaults to scanning data/raw/.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=500,
        help="Maximum records to sample per file (default: 500).",
    )
    args = parser.parse_args()

    files = [args.path] if args.path else list_data_files()
    if not files:
        print(f"No GRID data files found in: {DATA_RAW_DIR}")
        print("Place downloaded .jsonl.zst, .jsonl, .json, or .csv files into data/raw/ and re-run.")
        return

    for file_path in files:
        print("=" * 72)
        summary = summarize_file(file_path, max_records=args.limit)
        print(json.dumps(summary, indent=2, ensure_ascii=False, default=str)[:4000])


if __name__ == "__main__":
    main()
