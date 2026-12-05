"""Shared acquisition and raw-input checks for the daily map starters.

Run a day's prepare_data.py or map.py entry point. See scripts/SPEC.md for the
workflow contract and each day's MAP.md for map-specific instructions.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from datetime import datetime, timezone
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
import zipfile
import zlib

MAX_BYTES = 64 * 1024 * 1024
MAX_ARCHIVE_BYTES = 256 * 1024 * 1024
TIMEOUT_SECONDS = 45
FORMATS = {"geojson", "overpass", "csv", "zip", "geotiff"}


class StarterError(Exception):
    """An actionable configuration, acquisition, or input error."""


def safe_filename(value: object) -> bool:
    return (
        isinstance(value, str)
        and bool(value)
        and re.fullmatch(r"[a-z0-9][a-z0-9._-]*", value) is not None
        and not value.endswith(".")
        and Path(value).name == value
    )


def validate_url(url: object) -> None:
    if not isinstance(url, str):
        raise StarterError("Source URL must be an HTTPS URL.")
    try:
        parsed = urlparse(url)
        valid = parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password
        parsed.port
    except ValueError as exc:
        raise StarterError(f"Invalid source URL: {exc}") from exc
    if not valid:
        raise StarterError("Source URLs must use HTTPS without embedded credentials.")


def load_config(day_dir: Path) -> dict:
    try:
        config = json.loads((day_dir / "day.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise StarterError(f"Cannot read {day_dir / 'day.json'}: {exc}") from exc
    if not isinstance(config, dict):
        raise StarterError("day.json must contain an object.")
    day = config.get("day")
    if type(day) is not int or not 1 <= day <= 30:
        raise StarterError("day.json needs an integer day from 1 to 30.")
    if config.get("date") != f"2026-11-{day:02d}":
        raise StarterError("The date must match the November 2026 challenge day.")
    for key in ("theme", "concept"):
        if not isinstance(config.get(key), str) or not config[key].strip():
            raise StarterError(f"day.json needs a nonempty {key}.")
    for key in ("sources", "steps", "special_rules"):
        if not isinstance(config.get(key), list):
            raise StarterError(f"day.json needs a {key} list.")
    if not config["sources"] or not config["steps"]:
        raise StarterError("Every kit needs at least one source and a concrete processing plan.")
    for key in ("steps", "special_rules"):
        if any(not isinstance(item, str) or not item.strip() for item in config[key]):
            raise StarterError(f"{key} entries must be nonempty strings.")
    ids, filenames = set(), set()
    for source in config["sources"]:
        if not isinstance(source, dict):
            raise StarterError("Each source must be an object.")
        source_id = source.get("id")
        if not isinstance(source_id, str) or not re.fullmatch(r"[a-z][a-z0-9_-]*", source_id):
            raise StarterError("Source IDs must be lowercase identifiers.")
        filename = source.get("filename")
        if not safe_filename(filename):
            raise StarterError(f"{source_id}: filename must be a portable lowercase ASCII basename using letters, digits, dots, hyphens or underscores.")
        if source_id in ids or filename in filenames:
            raise StarterError("Source IDs and filenames must be unique within a day.")
        ids.add(source_id)
        filenames.add(filename)
        if not isinstance(source.get("format"), str) or source["format"] not in FORMATS:
            raise StarterError(f"{source_id}: unsupported input format.")
        for key in ("label", "attribution", "instructions"):
            if not isinstance(source.get(key), str) or not source[key].strip():
                raise StarterError(f"{source_id}: missing {key}.")
        validate_url(source.get("page"))
        if "url" not in source:
            raise StarterError(f"{source_id}: provide a URL or explicit null for manual inputs.")
        if source["url"] is not None:
            validate_url(source["url"])
        if source.get("format") == "overpass" and source["url"] is not None:
            if not isinstance(source.get("query"), str) or not source["query"].strip():
                raise StarterError(f"{source_id}: Overpass acquisition requires a query.")
        if "required" in source and type(source["required"]) is not bool:
            raise StarterError(f"{source_id}: required must be boolean.")
        encoding = source.get("encoding", "utf-8-sig")
        if not isinstance(encoding, str) or encoding not in {"utf-8-sig", "utf-8", "cp1252", "latin-1"}:
            raise StarterError(f"{source_id}: unsupported CSV encoding.")
        if "encoding" in source and source["format"] != "csv":
            raise StarterError(f"{source_id}: encoding applies only to CSV inputs.")
        columns = source.get("columns", [])
        if not isinstance(columns, list) or any(not isinstance(c, str) or not c for c in columns):
            raise StarterError(f"{source_id}: columns must be a list of header names.")
    reserved = {f"{filename}.provenance.json" for filename in filenames}
    if filenames & reserved:
        raise StarterError("Source filenames must not collide with generated provenance filenames.")
    return config


def inspect_input(path: Path, source: dict) -> list[str]:
    """Check raw structure, not geographic correctness or processing completion."""
    if not path.is_file():
        raise StarterError(f"Missing {path.name}.")
    size = path.stat().st_size
    if size == 0:
        raise StarterError(f"{path.name} is empty.")
    if size > MAX_BYTES:
        raise StarterError(f"{path.name} exceeds the {MAX_BYTES // (1024 * 1024)} MiB starter limit.")
    warnings = []
    kind = source["format"]
    try:
        if kind in {"geojson", "overpass"}:
            with path.open(encoding="utf-8-sig") as handle:
                payload = json.load(handle)
            if not isinstance(payload, dict):
                raise StarterError(f"{path.name}: expected a JSON object, not a page or scalar.")
            if kind == "geojson":
                if payload.get("type") != "FeatureCollection" or not isinstance(payload.get("features"), list):
                    raise StarterError(f"{path.name}: expected a GeoJSON FeatureCollection.")
                records = payload["features"]
                if any(not isinstance(f, dict) or f.get("type") != "Feature" for f in records):
                    raise StarterError(f"{path.name}: invalid GeoJSON feature records.")
            else:
                if payload.get("remark"):
                    raise StarterError(f"{path.name}: Overpass reported {payload['remark']}")
                if not isinstance(payload.get("elements"), list):
                    raise StarterError(f"{path.name}: expected an Overpass elements array (not GeoJSON).")
                records = payload["elements"]
                if any(not isinstance(e, dict) or e.get("type") not in {"node", "way", "relation"} for e in records):
                    raise StarterError(f"{path.name}: invalid Overpass element records.")
            if not records:
                warnings.append("Source contains zero features; inspect coverage/query before mapping.")
        elif kind == "csv":
            with path.open(newline="", encoding=source.get("encoding", "utf-8-sig")) as handle:
                reader = csv.DictReader(handle, strict=True)
                headers = reader.fieldnames
                if not headers or any(not field for field in headers) or len(set(headers)) != len(headers):
                    raise StarterError(f"{path.name}: missing or duplicate CSV headers.")
                missing = set(source.get("columns", [])) - set(headers)
                if missing:
                    raise StarterError(f"{path.name}: missing CSV columns {', '.join(sorted(missing))}.")
                count = 0
                for row in reader:
                    if None in row or any(value is None for value in row.values()):
                        raise StarterError(f"{path.name}: a CSV row does not match its headers.")
                    count += 1
                if not count:
                    warnings.append("CSV has headers but no observations; do not invent data to fill it.")
        elif kind == "zip":
            with zipfile.ZipFile(path) as archive:
                members = archive.infolist()
                if not members:
                    raise StarterError(f"{path.name}: archive contains no files.")
                if sum(item.file_size for item in members) > MAX_ARCHIVE_BYTES:
                    raise StarterError(f"{path.name}: expanded archive exceeds the starter safety limit.")
                for item in members:
                    parts = Path(item.filename.replace("\\", "/")).parts
                    if item.filename.startswith(("/", "\\")) or ".." in parts or ":" in item.filename:
                        raise StarterError(f"{path.name}: unsafe archive member name.")
                if archive.testzip() is not None:
                    raise StarterError(f"{path.name}: archive CRC check failed.")
            warnings.append("Archive integrity checked; GIS layers, CRS and geometry still need inspection.")
        elif kind == "geotiff":
            with path.open("rb") as handle:
                signature = handle.read(4)
            if signature not in {b"II*\x00", b"MM\x00*", b"II+\x00", b"MM\x00+"}:
                raise StarterError(f"{path.name}: expected a TIFF/BigTIFF header.")
            warnings.append("TIFF header only checked; CRS, georeferencing, bands and nodata require a raster tool.")
        else:
            raise StarterError(f"Unknown input format: {kind}.")
    except (ValueError, UnicodeError, csv.Error, zipfile.BadZipFile, zlib.error, RuntimeError) as exc:
        raise StarterError(f"{path.name}: invalid {kind} input: {exc}") from exc
    return warnings


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(64 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def provenance_path(path: Path) -> Path:
    return path.with_name(path.name + ".provenance.json")


def verify_cache(path: Path, source: dict) -> None:
    try:
        metadata = json.loads(provenance_path(path).read_text(encoding="utf-8"))
        if not isinstance(metadata, dict):
            raise ValueError("provenance must be an object")
        if metadata.get("url") != source["url"] or metadata.get("query") != source.get("query"):
            raise ValueError("source URL or query changed")
        if metadata.get("bytes") != path.stat().st_size or metadata.get("sha256") != file_hash(path):
            raise ValueError("size or SHA-256 mismatch")
        timestamp = datetime.fromisoformat(metadata["fetched_at"])
        if timestamp.tzinfo is None:
            raise ValueError("retrieval time lacks timezone")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise StarterError(f"{path.name}: cache provenance invalid ({exc}); use --download --refresh.") from exc


def publish_pair(staged_data: Path, staged_metadata: Path, destination: Path) -> None:
    """Publish validated data and metadata, rolling back data on metadata failure."""
    backup = None
    try:
        if destination.exists():
            with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=".previous-", delete=False) as handle:
                backup = Path(handle.name)
            shutil.copyfile(destination, backup)
        data_published = False
        try:
            os.replace(staged_data, destination)
            data_published = True
            os.replace(staged_metadata, provenance_path(destination))
        except OSError as publication_error:
            if data_published:
                try:
                    if backup is None:
                        destination.unlink(missing_ok=True)
                    else:
                        os.replace(backup, destination)
                        backup = None
                except OSError as rollback_error:
                    recovery = str(backup) if backup is not None else str(destination)
                    backup = None
                    raise StarterError(
                        f"Cache publication and rollback failed ({rollback_error}); "
                        f"recover the previous data from {recovery} and verify its provenance before reuse."
                    ) from publication_error
            raise
    finally:
        if backup is not None:
            backup.unlink(missing_ok=True)


def acquire(raw_dir: Path, source: dict, refresh: bool = False) -> tuple[str, list[str]]:
    if source["url"] is None:
        return "manual", []
    destination = raw_dir / source["filename"]
    if destination.exists() and not refresh:
        verify_cache(destination, source)
        return "cached", inspect_input(destination, source)
    raw_dir.mkdir(parents=True, exist_ok=True)
    temporary_paths = []
    try:
        body = urlencode({"data": source["query"]}).encode() if source.get("query") else None
        request = Request(
            source["url"], data=body,
            headers={"User-Agent": "30DayMapChallenge-starter/0.1", "Accept": "*/*"},
        )
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            validate_url(response.geturl())
            length = response.headers.get("Content-Length")
            if length is not None:
                try:
                    announced_size = int(length)
                except ValueError as exc:
                    raise StarterError("Server sent an invalid Content-Length.") from exc
                if announced_size < 0 or announced_size > MAX_BYTES:
                    raise StarterError("Download exceeds the starter size limit.")
            with tempfile.NamedTemporaryFile(dir=raw_dir, prefix=".download-", delete=False) as handle:
                temporary = Path(handle.name)
                temporary_paths.append(temporary)
                size = 0
                while chunk := response.read(64 * 1024):
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise StarterError("Download exceeded the starter size limit.")
                    handle.write(chunk)
            if length is not None and size != announced_size:
                raise StarterError("Incomplete response: Content-Length does not match downloaded bytes.")
        warnings = inspect_input(temporary, source)
        metadata = {
            "url": source["url"],
            "query": source.get("query"),
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "bytes": size,
            "sha256": file_hash(temporary),
        }
        with tempfile.NamedTemporaryFile(dir=raw_dir, prefix=".provenance-", mode="w", encoding="utf-8", delete=False) as handle:
            temp_metadata = Path(handle.name)
            temporary_paths.append(temp_metadata)
            json.dump(metadata, handle, indent=2)
            handle.write("\n")
        publish_pair(temporary, temp_metadata, destination)
        return "downloaded", warnings
    except (HTTPError, URLError, HTTPException, TimeoutError, OSError) as exc:
        raise StarterError(f"{source['id']}: acquisition failed ({exc}). Retry later or inspect the source page.") from exc
    finally:
        for path in temporary_paths:
            path.unlink(missing_ok=True)


def describe(config: dict) -> None:
    print(f"Day {config['day']:02d} · {config['date']} · {config['theme']}")
    print(config["concept"])
    print("STARTER ONLY: raw input checks do not implement processing or finish a map.")
    for rule in config["special_rules"]:
        print(f"Special requirement: {rule}")


def check_inputs(day_dir: Path, config: dict) -> bool:
    ready = True
    for source in config["sources"]:
        path = day_dir / "data" / "raw" / source["filename"]
        if not path.exists() and not source.get("required", True):
            print(f"OPTIONAL missing: {source['id']} — {source['instructions']}")
            continue
        try:
            warnings = inspect_input(path, source)
            if source["url"] is not None:
                verify_cache(path, source)
            print(f"OK raw structure: {source['id']}")
            for warning in warnings:
                print(f"  Warning: {warning}")
        except (StarterError, OSError) as exc:
            if source.get("required", True):
                print(f"NOT READY: {source['id']} — {exc}")
                ready = False
            else:
                print(f"OPTIONAL invalid input: {source['id']} — {exc}")
            print(f"  Next: {source['instructions']}")
    print("Readiness covers raw inputs only; verify geography, dates, licenses, and human requirements in MAP.md.")
    return ready


def prepare_main(day_dir: Path) -> int:
    parser = argparse.ArgumentParser(description="List or explicitly acquire this day's raw inputs; no map rendering.")
    parser.add_argument("--download", action="store_true", help="Acquire public inputs; report manual inputs without fabricating them.")
    parser.add_argument("--source", metavar="ID", help="Limit acquisition to a single source ID.")
    parser.add_argument("--refresh", action="store_true", help="Replace a cached input only after a new download validates.")
    args = parser.parse_args()
    if (args.source or args.refresh) and not args.download:
        parser.error("--source and --refresh require --download")
    try:
        day_dir = day_dir.resolve()
        config = load_config(day_dir)
        describe(config)
        selected = config["sources"]
        if args.source:
            selected = [source for source in selected if source["id"] == args.source]
            if not selected:
                parser.error(f"unknown source {args.source!r}; see day.json")
        failed = False
        for source in selected:
            print(f"\n{source['id']}: {source['label']} ({source['format']})")
            print(f"  Source: {source['page']}")
            print(f"  Attribution: {source['attribution']}")
            print(f"  Next: {source['instructions']}")
            if not args.download:
                print(f"  Acquisition: {'manual' if source['url'] is None else 'public download available'}")
                continue
            try:
                status, warnings = acquire(day_dir / "data" / "raw", source, args.refresh)
                if status == "manual":
                    print("  MANUAL — not downloaded or created; follow the source instructions.")
                else:
                    print(f"  {status.upper()}: data/raw/{source['filename']}")
                for warning in warnings:
                    print(f"  Warning: {warning}")
            except (StarterError, OSError) as exc:
                failed = True
                print(f"  ERROR: {exc}")
        if not args.download:
            print("\nNo network or file changes. Use --download [--source ID] to acquire public data.")
        print("Run map.py --check for local raw-input readiness; rendering remains a starter.")
        return 1 if failed else 0
    except (StarterError, OSError) as exc:
        print(f"ERROR: {exc}")
        return 1


def map_main(day_dir: Path, renderer: Callable[[Path, Path], None]) -> int:
    parser = argparse.ArgumentParser(description="Check this day's raw inputs or invoke its unfinished render hook.")
    parser.add_argument("--check", action="store_true", help="Offline input checks only; never downloads or renders.")
    args = parser.parse_args()
    try:
        day_dir = day_dir.resolve()
        config = load_config(day_dir)
        describe(config)
        if not check_inputs(day_dir, config):
            return 1
        if args.check:
            print("Raw-input checks passed. This does NOT mean the map or manual tasks are complete.")
            return 0
        print("Invoking the starter render hook; no finished map is implemented yet.")
        renderer(day_dir / "data" / "raw", day_dir / "output")
        return 0
    except NotImplementedError as exc:
        print(f"NOT IMPLEMENTED: {exc}")
        return 2
    except (StarterError, OSError) as exc:
        print(f"ERROR: {exc}")
        return 1
