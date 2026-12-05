"""Load and validate roadmap/index.yaml and roadmap/<track>.yaml.

Follows `registry.load_sources` for shape: `yaml.safe_load`, `describe_yaml_error` for
a parse failure, and a domain-specific error naming the file and the offending field.

The loader checks the YAML's structure and names the file and field at fault.
`roadmap_documents` then validates every document it emits against its published
schema (src/dfo_docs/schema/), so the build refuses any roadmap the schemas refuse and
the site, which reads the same schemas, never meets one. Three rules the published schemas cannot express on their own
because they span more than one document -- a track named in the index having a
document whose own `track` agrees, a category an entry names being declared in its own
track, and entry ids being unique across all tracks together -- are build guards
(`dfo_docs.guards`).

`load_roadmap` returns each document's own content. `roadmap_documents` adds the
run's shared envelope fields (`schema_version`, `generated_at`, `generator_commit`),
identical across the index and every track, and gives the documents the site corpus
carries at `roadmap.json` and `roadmap/<track>.json` (docs/contracts/docs-corpus.md,
"Roadmap").
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import best_match
from jsonschema.protocols import Validator

from dfo_docs.models import (
    ROADMAP_INDEX_SCHEMA_VERSION,
    ROADMAP_TRACK_SCHEMA_VERSION,
    EntryStatus,
    RoadmapCategory,
    RoadmapEntry,
    RoadmapTrackRef,
)
from dfo_docs.yaml_errors import describe_yaml_error

_ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_EXPECTED_RE = re.compile(r"^[0-9]{4}-Q[1-4]$")
_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_ENTRY_ID_MAX_LENGTH = 64
_PROVENANCE_RE = re.compile(r"^provenance/[A-Za-z0-9]+$")

_INDEX_FILE = "index.yaml"

# The roadmap index's path in the site corpus, beside `corpus.json`, and the pattern of
# a track document's path there, `roadmap/<track>.json`.
ROADMAP_INDEX_FILE = "roadmap.json"

_TRACK_FILE_RE = re.compile(r"^roadmap/(?!meta\.json$)[a-z0-9]+(-[a-z0-9]+)*\.json$")
_INDEX_REQUIRED_FIELDS = ("id", "label")
_TRACK_REQUIRED_FIELDS = ("track", "categories", "entries")
_CATEGORY_REQUIRED_FIELDS = ("id", "label")
_ENTRY_REQUIRED_FIELDS = ("id", "title", "description", "status")


def is_roadmap_file(relative: str) -> bool:
    """True for the roadmap index or a track document, by its path in the site corpus."""
    return relative == ROADMAP_INDEX_FILE or bool(_TRACK_FILE_RE.match(relative))


class RoadmapError(ValueError):
    """roadmap/index.yaml or a roadmap/<track>.yaml failed to load or validate."""


@dataclass(frozen=True)
class RoadmapTrackContent:
    """One track's own content, read from roadmap/<id>.yaml.

    Carries everything `cli.py` needs to emit that track's published document except
    the run's shared envelope fields (`schema_version`, `generated_at`,
    `generator_commit`), which are identical across the index and every track and are
    added once, at emission, rather than read here.
    """

    track: str
    categories: tuple[RoadmapCategory, ...]
    entries: tuple[RoadmapEntry, ...]


def load_roadmap(
    roadmap_dir: Path,
) -> tuple[tuple[RoadmapTrackRef, ...], dict[str, RoadmapTrackContent]]:
    """Load and structurally validate every file under `roadmap_dir`.

    Returns `(index, tracks)`. `index` is roadmap/index.yaml's ordered list of tracks,
    in tab display order with the first as the default tab; each entry's `file` is
    derived as `roadmap/<id>.json` rather than read from the source file. `tracks`
    maps each track's id to its own `RoadmapTrackContent`, read from
    `roadmap/<id>.yaml`.

    Raises RoadmapError, naming the file and the offending field, when `roadmap_dir`
    itself does not exist, on malformed YAML, a missing required field, an `id` that
    is not lowercase-hyphen (or, for an entry id, exceeds 64 characters), a `status`
    outside the four-value enum, an `expected` that is not `YYYY-QN`, a `released_on`
    that is not an ISO 8601 date, a `provenance` that is not a provenance dcid, a `url`
    that is not https://, or a status/field combination the published track schema's conditional rules forbid: a
    `released` entry must carry `released_on` and must not carry `expected`; any other
    entry must carry none of `released_on`, `version` and `provenance`; a `planned` or
    `in-development` entry must carry `expected`.
    """
    if not roadmap_dir.is_dir():
        raise RoadmapError(f"{roadmap_dir}: no such directory")

    index = _load_index(roadmap_dir / _INDEX_FILE)
    tracks = {
        track_ref.id: _load_track(roadmap_dir / f"{track_ref.id}.yaml")
        for track_ref in index
    }
    return index, tracks


def _load_index(path: Path) -> tuple[RoadmapTrackRef, ...]:
    raw = _read_yaml_list(path)
    if not raw:
        raise RoadmapError(f"{path}: expected at least one track")

    seen_ids: set[str] = set()
    refs: list[RoadmapTrackRef] = []
    for row in raw:
        if not isinstance(row, dict):
            raise RoadmapError(
                f"{path}: expected a mapping for each track, got {row!r}"
            )
        for field_name in _INDEX_REQUIRED_FIELDS:
            if field_name not in row:
                raise RoadmapError(
                    f"{path}: track missing required field {field_name!r}: {row!r}"
                )

        track_id = row["id"]
        _validate_id(path, "id", track_id)
        if track_id == "meta":
            # roadmap/meta.json is the name the site corpus gives a docs
            # folder's meta file.
            raise RoadmapError(f"{path}: the track id 'meta' is reserved")
        if track_id in seen_ids:
            raise RoadmapError(f"{path}: duplicate track id {track_id!r}")
        seen_ids.add(track_id)

        refs.append(
            RoadmapTrackRef(
                id=track_id,
                label=row["label"],
                file=f"roadmap/{track_id}.json",
                description=row.get("description"),
            )
        )
    return tuple(refs)


def _load_track(path: Path) -> RoadmapTrackContent:
    raw = _read_yaml_mapping(path)
    for field_name in _TRACK_REQUIRED_FIELDS:
        if field_name not in raw:
            raise RoadmapError(f"{path}: missing required field {field_name!r}")

    track_id = raw["track"]
    _validate_id(path, "track", track_id)

    categories_raw = raw["categories"]
    if not isinstance(categories_raw, list):
        raise RoadmapError(f"{path}: categories must be a list")
    categories = tuple(_parse_category(path, row) for row in categories_raw)

    entries_raw = raw["entries"]
    if not isinstance(entries_raw, list):
        raise RoadmapError(f"{path}: entries must be a list")
    entries = tuple(_parse_entry(path, row) for row in entries_raw)

    return RoadmapTrackContent(track=track_id, categories=categories, entries=entries)


def _parse_category(path: Path, row: Any) -> RoadmapCategory:
    if not isinstance(row, dict):
        raise RoadmapError(f"{path}: expected a mapping for each category, got {row!r}")
    for field_name in _CATEGORY_REQUIRED_FIELDS:
        if field_name not in row:
            raise RoadmapError(
                f"{path}: category missing required field {field_name!r}: {row!r}"
            )
    _validate_id(path, "categories[].id", row["id"])
    return RoadmapCategory(id=row["id"], label=row["label"])


def _parse_entry(path: Path, row: Any) -> RoadmapEntry:
    if not isinstance(row, dict):
        raise RoadmapError(f"{path}: expected a mapping for each entry, got {row!r}")
    for field_name in _ENTRY_REQUIRED_FIELDS:
        if field_name not in row:
            raise RoadmapError(
                f"{path}: entry missing required field {field_name!r}: {row!r}"
            )

    entry_id = row["id"]
    _validate_id(path, "entries[].id", entry_id, max_length=_ENTRY_ID_MAX_LENGTH)

    status_raw = row["status"]
    try:
        status = EntryStatus(status_raw)
    except ValueError as exc:
        allowed = [member.value for member in EntryStatus]
        raise RoadmapError(
            f"{path}: entry {entry_id!r} has status {status_raw!r}, "
            f"not one of {allowed}"
        ) from exc

    expected = row.get("expected")
    if expected is not None and not _EXPECTED_RE.match(str(expected)):
        raise RoadmapError(
            f"{path}: entry {entry_id!r} has expected {expected!r}, "
            "which does not match YYYY-QN"
        )

    released_on = row.get("released_on")
    if released_on is not None and not _DATE_RE.match(str(released_on)):
        raise RoadmapError(
            f"{path}: entry {entry_id!r} has released_on {released_on!r}, "
            "which is not an ISO 8601 date"
        )

    version = row.get("version")

    provenance = row.get("provenance")
    if provenance is not None and not _PROVENANCE_RE.match(str(provenance)):
        raise RoadmapError(
            f"{path}: entry {entry_id!r} has provenance {provenance!r}, "
            "which is not a provenance dcid such as provenance/OECDDAC1"
        )

    url = row.get("url")
    if url is not None and not str(url).startswith("https://"):
        raise RoadmapError(
            f"{path}: entry {entry_id!r} has url {url!r}, which is not an https:// URL"
        )

    if status is EntryStatus.RELEASED:
        if released_on is None:
            raise RoadmapError(
                f"{path}: entry {entry_id!r} is released and must carry released_on"
            )
        if expected is not None:
            raise RoadmapError(
                f"{path}: entry {entry_id!r} is released and must not carry expected"
            )
    else:
        if released_on is not None:
            raise RoadmapError(
                f"{path}: entry {entry_id!r} is {status.value} and must not carry "
                "released_on"
            )
        if version is not None:
            raise RoadmapError(
                f"{path}: entry {entry_id!r} is {status.value} and must not carry "
                "version"
            )
        if provenance is not None:
            raise RoadmapError(
                f"{path}: entry {entry_id!r} is {status.value} and must not carry "
                "provenance"
            )
        if (
            status in (EntryStatus.PLANNED, EntryStatus.IN_DEVELOPMENT)
            and expected is None
        ):
            raise RoadmapError(
                f"{path}: entry {entry_id!r} is {status.value} and must carry expected"
            )

    categories = tuple(row.get("categories", []))

    return RoadmapEntry(
        id=entry_id,
        title=row["title"],
        description=row["description"],
        status=status,
        categories=categories,
        expected=expected,
        released_on=released_on,
        version=version,
        provenance=provenance,
        url=url,
    )


def _validate_id(
    path: Path, field_name: str, value: Any, *, max_length: int | None = None
) -> None:
    if not isinstance(value, str) or not _ID_RE.match(value):
        raise RoadmapError(f"{path}: {field_name} {value!r} is not lowercase-hyphen")
    if max_length is not None and len(value) > max_length:
        raise RoadmapError(
            f"{path}: {field_name} {value!r} exceeds {max_length} characters"
        )


def _read_yaml_list(path: Path) -> list[Any]:
    data = _read_yaml(path)
    if not isinstance(data, list):
        raise RoadmapError(f"{path}: expected a list at the top level")
    return data


def _read_yaml_mapping(path: Path) -> dict[str, Any]:
    data = _read_yaml(path)
    if not isinstance(data, dict):
        raise RoadmapError(f"{path}: expected a mapping at the top level")
    return data


def _read_yaml(path: Path) -> Any:
    try:
        text = path.read_text()
    except FileNotFoundError as exc:
        raise RoadmapError(f"{path}: file not found") from exc

    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise RoadmapError(f"{path}: {describe_yaml_error(exc)}") from exc


def roadmap_documents(
    index: Sequence[RoadmapTrackRef],
    tracks: Mapping[str, RoadmapTrackContent],
    *,
    generated_at: str,
    generator_commit: str | None,
) -> dict[str, dict[str, object]]:
    """The roadmap index and every track document, by path in the site corpus.

    `roadmap.json` lists the tracks in tab order, and each track's document sits at
    the `file` its index entry names. `generated_at` and `generator_commit` are the
    build's own, the values `corpus.json` carries, so every document of one build
    shares them. A field without a value is left out.
    """
    documents: dict[str, dict[str, object]] = {
        ROADMAP_INDEX_FILE: _without_none(
            {
                "schema_version": ROADMAP_INDEX_SCHEMA_VERSION,
                "generated_at": generated_at,
                "generator_commit": generator_commit,
                "tracks": [_track_ref_json(ref) for ref in index],
            }
        )
    }
    for ref in index:
        content = tracks[ref.id]
        documents[ref.file] = _without_none(
            {
                "schema_version": ROADMAP_TRACK_SCHEMA_VERSION,
                "generated_at": generated_at,
                "generator_commit": generator_commit,
                "track": content.track,
                "categories": [
                    {"id": category.id, "label": category.label}
                    for category in content.categories
                ],
                "entries": [_entry_json(entry) for entry in content.entries],
            }
        )
    for relative, document in documents.items():
        _check_schema(relative, document)
    return documents


@cache
def _validator(schema_file: str) -> Validator:
    text = (resources.files("dfo_docs") / "schema" / schema_file).read_text("utf-8")
    return Draft202012Validator(json.loads(text), format_checker=FormatChecker())


def _check_schema(relative: str, document: dict[str, object]) -> None:
    """Raise `RoadmapError` when `document` breaks the published schema for its
    path: roadmap.schema.json for `roadmap.json`, roadmap-track.schema.json for a
    track document."""
    schema_file = (
        "roadmap.schema.json"
        if relative == ROADMAP_INDEX_FILE
        else "roadmap-track.schema.json"
    )
    error = best_match(_validator(schema_file).iter_errors(document))
    if error is not None:
        at = "/".join(str(part) for part in error.absolute_path) or "(root)"
        raise RoadmapError(f"{relative} breaks {schema_file} at {at}: {error.message}")


def _without_none(raw: dict[str, object]) -> dict[str, object]:
    return {key: value for key, value in raw.items() if value is not None}


def _track_ref_json(ref: RoadmapTrackRef) -> dict[str, object]:
    return _without_none(
        {
            "id": ref.id,
            "label": ref.label,
            "description": ref.description,
            "file": ref.file,
        }
    )


def _entry_json(entry: RoadmapEntry) -> dict[str, object]:
    return _without_none(
        {
            "id": entry.id,
            "title": entry.title,
            "description": entry.description,
            "categories": list(entry.categories) or None,
            "status": entry.status.value,
            "expected": entry.expected,
            "released_on": entry.released_on,
            "version": entry.version,
            "provenance": entry.provenance,
            "url": entry.url,
        }
    )
