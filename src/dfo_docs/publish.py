"""Publish a built site corpus to a docs bucket, as `docs/contracts/docs-corpus.md`
defines under "Published versions".

`publish_site_corpus` reads a `--site-out` directory, refuses it when a corpus check
fails, when its archive passes a size or entry limit of the site's (`MAX_ARCHIVE_BYTES`
and the rest), when a page or file that `baseline-urls.yaml` lists or the live version
serves is gone without a redirect, or when the version is older than the live one, and
then writes the version in an order that keeps a half-published version invisible: every
file under `versions/<version>/files/`, then `versions/<version>/version.json`, then
`versions/<version>/corpus.tar.gz`, then `current.json` at the bucket root. A failure
before the pointer write leaves the site on the old version. After the pointer moves,
complete versions beyond the retention count are deleted, always keeping the live
version, the one it replaced, and the version `good.json` marks, and nothing is pruned
while `good.json` is absent; a failure there is reported as a warning, since the
publish has happened.

Each version carries a content digest (`content_digest`): the SHA-256 of what the site
serves from it, leaving out the build fields of `corpus.json` and the roadmap files. `current.json` and
`version.json` record it as `content_sha256`, and a publish whose corpus has the live
version's digest writes nothing, so hourly builds of unchanged sources add no versions.

A version is complete once its archive exists, and a rerun picks up where a failed run
stopped. With no archive, the run uploads the version, completing a partial upload.
With the same archive bytes already there, it only writes `current.json`, which also
rolls back to a kept version. With `current.json` already naming the version, it
writes nothing. An archive with other bytes under the same version id is a different
build, and the run refuses it.

`promote_site_corpus` copies a named version, whose archive must have a given SHA-256
and which the source's `good.json` must mark, from one bucket (staging) into another
(production), byte for byte and under the same
version id, with the same refusals and the same write order. The baseline check runs on
every publish and promote, including the first one to a bucket with no `current.json`.

`mark_good` writes `good.json`, naming a version that passed a smoke test, and pruning
keeps that version. `restore_version` points `current.json` at a version already in the
bucket after checking its archive hash, and writes `paused.json`; while that marker
exists, publish and promote refuse to write unless told to ignore it, checking it at
the start and again just before the pointer write, and `resume_publishing` deletes it.

A bucket is a `gs://<name>` location, reached through the Cloud Storage JSON API with
Application Default Credentials, or a local directory (a path or `file://` URL) that
stands in for one in local runs.
"""

from __future__ import annotations

import argparse
import contextlib
import gzip
import hashlib
import io
import json
import mimetypes
import re
import sys
import tarfile
import tempfile
import time
import zlib
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum
from pathlib import Path
from typing import Protocol
from urllib.parse import quote, unquote, urlparse

import google.auth
import requests
from google.auth.transport.requests import AuthorizedSession

from dfo_docs.guards import Finding, Severity, guard_failed
from dfo_docs.roadmap import is_roadmap_file
from dfo_docs.site_checks import (
    BASELINE_FILE,
    REQUIRED_PAGES_FILE,
    Baseline,
    Redirect,
    SiteChecksError,
    check_baseline,
    check_site_files,
    load_baseline,
    load_required_pages,
    page_path,
)
from dfo_docs.site_corpus import CONTRACT_VERSION, CORPUS_FILE, META_FILE

POINTER = "current.json"
VERSIONS_PREFIX = "versions/"
ARCHIVE_NAME = "corpus.tar.gz"
FILES_DIR = "files/"
VERSION_RECORD = "version.json"
GOOD_MARKER = "good.json"
PAUSE_MARKER = "paused.json"
DEFAULT_KEEP = 2

_VERSION_RE = re.compile(r"^\d{8}T\d{6}Z-[0-9a-f]{7}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
# The `corpus.json` fields a build sets from its own clock and commit. The content
# digest leaves them out, so a rebuild of unchanged sources has the same digest.
_BUILD_FIELDS = frozenset({"version", "generated_at", "generator_commit"})
# The contract serves the skill zips and nothing else from `files/`. The prefix is the
# site's own origin, so a stray `.html` or `.svg` here would run with its sessions.
_SERVED_SUFFIXES = frozenset({".zip"})
# Figure files go into the archive beside the pages that name them, and the site
# inlines them after its own checks. The build refuses one the site would refuse.
_ARCHIVED_SUFFIXES = frozenset({".md", ".svg"})

# The site's limits on a version's archive, named as in the website's
# `src/lib/docs/source/archive.ts`. The site refuses an archive past any of them and
# keeps serving the version before it, so `publish_site_corpus` refuses it first.

# The compressed archive.
MAX_ARCHIVE_BYTES = 5 * 1024 * 1024
# The tar after gunzip, headers and padding included. The site's `MAX_UNPACKED_BYTES`,
# 20 MiB across the files alone, never binds first, since a tar holds its files' bytes
# and more.
MAX_TAR_BYTES = 20 * 1024 * 1024
# One file.
MAX_FILE_BYTES = 1024 * 1024
# Tar headers, extended and long-name records included.
MAX_ENTRIES = 3000
_TAR_BLOCK = 512

_GCS_API = "https://storage.googleapis.com/storage/v1/b"
_GCS_UPLOAD = "https://storage.googleapis.com/upload/storage/v1/b"
_GCS_SCOPE = "https://www.googleapis.com/auth/devstorage.read_write"
_TIMEOUT_SECONDS = 120
# Cloud Storage asks clients to retry these with exponential backoff.
_RETRY_STATUSES = frozenset({408, 429, 500, 502, 503, 504})
_ATTEMPTS = 5


class PublishError(RuntimeError):
    """The corpus cannot be published: it is malformed, already published, not newer
    than the live version, or the live version it would replace cannot be read."""


class CorpusRefusedError(PublishError):
    """The corpus failed a check; `findings` lists every error."""

    def __init__(self, findings: Sequence[Finding]) -> None:
        self.findings = tuple(findings)
        super().__init__(
            f"refused: {sum(f.severity is Severity.ERROR for f in findings)} "
            "corpus check(s) failed"
        )


class PublishingPausedError(PublishError):
    """The bucket holds `paused.json`, which a restore wrote; `marker` is its content."""

    def __init__(self, marker: dict[str, object]) -> None:
        self.marker = marker
        super().__init__(
            f"publishing is paused: {PAUSE_MARKER} records a restore of "
            f"{marker.get('version')} at {marker.get('paused_at')} "
            f"({marker.get('reason')}); run `dfo-docs-publish resume` to publish "
            "again, or pass --ignore-pause"
        )


class Bucket(Protocol):
    """The object store calls the publisher makes."""

    def read(self, name: str) -> bytes | None:
        """The object's bytes, or `None` when it does not exist."""
        ...

    def write(self, name: str, data: bytes, *, content_type: str) -> None:
        """Write the object in one call, replacing any object of that name."""
        ...

    def names(self, prefix: str) -> list[str]:
        """Every object name that starts with `prefix`."""
        ...

    def delete(self, name: str) -> None:
        """Delete the object."""
        ...


class LocalBucket:
    """A directory standing in for a bucket: object names are paths below `root`."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def read(self, name: str) -> bytes | None:
        path = self._path(name)
        return path.read_bytes() if path.is_file() else None

    def write(self, name: str, data: bytes, *, content_type: str) -> None:
        path = self._path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        # Write beside the target and rename, so a reader sees the old object or the
        # new one, as it would in Cloud Storage.
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            handle.write(data)
        Path(handle.name).replace(path)

    def names(self, prefix: str) -> list[str]:
        if not self.root.is_dir():
            return []
        found = (path.relative_to(self.root).as_posix() for path in self._files())
        return sorted(name for name in found if name.startswith(prefix))

    def delete(self, name: str) -> None:
        self._path(name).unlink()

    def _files(self) -> Iterable[Path]:
        return (path for path in self.root.rglob("*") if path.is_file())

    def _path(self, name: str) -> Path:
        if name.startswith("/") or ".." in name.split("/"):
            raise PublishError(f"object name {name!r} leaves the bucket directory")
        return self.root / name


class GcsBucket:
    """A Cloud Storage bucket through the JSON API.

    A request that fails with 408, 429 or a 5xx status, or with a connection error or
    timeout, is retried up to five times in all, waiting 1, 2, 4 and 8 seconds.
    """

    def __init__(
        self,
        name: str,
        session: requests.Session,
        *,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.name = name
        self.session = session
        self.sleep = sleep

    def read(self, name: str) -> bytes | None:
        response = self._request(
            "GET", f"{_GCS_API}/{self.name}/o/{quote(name, safe='')}", alt="media"
        )
        if response.status_code == 404:
            return None
        _raise_for_status(response)
        return response.content

    def write(self, name: str, data: bytes, *, content_type: str) -> None:
        response = self._request(
            "POST",
            f"{_GCS_UPLOAD}/{self.name}/o",
            uploadType="media",
            name=name,
            data=data,
            content_type=content_type,
        )
        _raise_for_status(response)

    def names(self, prefix: str) -> list[str]:
        found: list[str] = []
        token: str | None = None
        while True:
            response = self._request(
                "GET",
                f"{_GCS_API}/{self.name}/o",
                prefix=prefix,
                fields="items(name),nextPageToken",
                **({"pageToken": token} if token else {}),
            )
            _raise_for_status(response)
            body = response.json()
            found.extend(item["name"] for item in body.get("items", []))
            if not (token := body.get("nextPageToken")):
                return found

    def delete(self, name: str) -> None:
        """Delete the object; an object that is already gone counts as deleted."""
        response = self._request(
            "DELETE", f"{_GCS_API}/{self.name}/o/{quote(name, safe='')}"
        )
        if response.status_code != 404:
            _raise_for_status(response)

    def _request(
        self,
        method: str,
        url: str,
        *,
        data: bytes | None = None,
        content_type: str | None = None,
        **params: str,
    ) -> requests.Response:
        headers = {"Content-Type": content_type} if content_type else None
        for attempt in range(_ATTEMPTS):
            last = attempt == _ATTEMPTS - 1
            try:
                response = self.session.request(
                    method,
                    url,
                    params=params,
                    data=data,
                    headers=headers,
                    timeout=_TIMEOUT_SECONDS,
                )
            except (requests.ConnectionError, requests.Timeout) as exc:
                if last:
                    raise PublishError(
                        f"{method} {url} failed after {_ATTEMPTS} attempts: {exc}"
                    ) from exc
            else:
                if last or response.status_code not in _RETRY_STATUSES:
                    return response
            self.sleep(2**attempt)
        raise AssertionError("unreachable")  # the last attempt returns or raises


def _raise_for_status(response: requests.Response) -> None:
    if not response.ok:
        raise PublishError(
            f"{response.request.method} {response.url} failed with "
            f"{response.status_code}: {response.text[:300]}"
        )


def open_bucket(location: str) -> Bucket:
    """The bucket at `gs://<name>`, or the directory at a path or `file://` URL."""
    parsed = urlparse(location)
    if parsed.scheme == "gs":
        if not parsed.netloc or parsed.path.strip("/"):
            raise PublishError(f"{location!r} is not a gs://<bucket> location")
        credentials, _ = google.auth.default(scopes=[_GCS_SCOPE])
        return GcsBucket(parsed.netloc, AuthorizedSession(credentials))
    if parsed.scheme == "file":
        return LocalBucket(Path(unquote(parsed.path)))
    if parsed.scheme:
        raise PublishError(f"{location!r}: a bucket is gs://<name>, file://, or a path")
    return LocalBucket(Path(location))


@dataclass(frozen=True)
class Corpus:
    """A site corpus read from disk: its version, redirects, and files by kind."""

    root: Path
    version: str
    redirects: tuple[Redirect, ...]
    archived: tuple[str, ...]
    served: tuple[str, ...]


@dataclass(frozen=True)
class Published:
    """What a publish wrote and deleted. `unchanged` is true when `current.json`
    already named the version, or a version with the same content digest, and nothing
    was written."""

    pointer: dict[str, object]
    uploaded: tuple[str, ...]
    pruned: tuple[str, ...]
    warnings: tuple[str, ...] = ()
    unchanged: bool = False


def read_corpus(root: Path) -> Corpus:
    """Read the site corpus at `root` and sort its files into the archive and `files/`.

    Raises:
        PublishError: `corpus.json` is missing or names another contract version, or
            the corpus holds a file the contract does not allow.
    """
    try:
        meta = json.loads((root / CORPUS_FILE).read_text())
    except FileNotFoundError as exc:
        raise PublishError(
            f"{root} holds no {CORPUS_FILE}; is it a site corpus?"
        ) from exc
    if meta.get("contract_version") != CONTRACT_VERSION:
        raise PublishError(
            f"{CORPUS_FILE} has contract_version {meta.get('contract_version')!r}; "
            f"this publisher writes version {CONTRACT_VERSION}"
        )
    version = meta.get("version")
    if not isinstance(version, str) or not _VERSION_RE.match(version):
        raise PublishError(f"{CORPUS_FILE} has a malformed version: {version!r}")
    redirects = _redirects(meta)

    archived: list[str] = []
    served: list[str] = []
    problems: list[str] = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        if path.is_symlink():
            problems.append(f"{relative} is a symlink")
        elif not path.is_file():
            continue
        elif (
            path.suffix in _ARCHIVED_SUFFIXES
            or path.name == META_FILE
            or relative == CORPUS_FILE
            or is_roadmap_file(relative)
        ):
            archived.append(relative)
        elif path.suffix in _SERVED_SUFFIXES:
            served.append(relative)
        else:
            problems.append(
                f"{relative} is not a page, a meta.json, a roadmap file, a figure "
                "SVG, or a skill zip"
            )
    if problems:
        raise PublishError(
            "the corpus holds files the contract refuses: " + "; ".join(problems)
        )
    return Corpus(root, version, redirects, tuple(archived), tuple(served))


def _redirects(meta: dict[str, object]) -> tuple[Redirect, ...]:
    rows = meta.get("redirects", [])
    if not isinstance(rows, list):
        raise PublishError(f"{CORPUS_FILE}: redirects is not a list: {rows!r}")
    redirects: list[Redirect] = []
    for row in rows:
        source = row.get("from") if isinstance(row, dict) else None
        target = row.get("to") if isinstance(row, dict) else None
        if not isinstance(source, str) or not isinstance(target, str):
            raise PublishError(
                f"{CORPUS_FILE}: every redirect needs a string from and to: {row!r}"
            )
        redirects.append(Redirect(source.strip("/"), target.strip("/")))
    return tuple(redirects)


def build_archive(corpus: Corpus) -> bytes:
    """A gzip tar of the corpus's pages, figure SVGs, `meta.json` files, `corpus.json`
    and roadmap files.

    Entries are sorted and carry no time or owner, so the same corpus gives the same
    bytes and the same SHA-256.
    """
    buffer = io.BytesIO()
    with (
        gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0) as compressed,
        tarfile.open(fileobj=compressed, mode="w", format=tarfile.PAX_FORMAT) as tar,
    ):
        for name in corpus.archived:
            data = (corpus.root / name).read_bytes()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o644
            tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def check_site_archive(root: Path) -> None:
    """Refuse the site corpus at `root` when its archive passes a site limit, as
    `publish_site_corpus` would.

    Raises:
        PublishError: the corpus is unreadable or its archive passes a limit.
    """
    _refuse_oversized(build_archive(read_corpus(root)))


def _refuse_oversized(archive: bytes) -> None:
    """Refuse a gzip tar that passes one of the site's limits (`MAX_ARCHIVE_BYTES` and
    the rest), counting as the site's `unpackCorpusArchive` counts.

    Raises:
        PublishError: the archive passes a limit.
    """
    if len(archive) > MAX_ARCHIVE_BYTES:
        raise PublishError(
            f"the archive is {len(archive):,} bytes, over the site's limit of "
            f"{MAX_ARCHIVE_BYTES:,}"
        )
    tar = zlib.decompressobj(wbits=31).decompress(archive, MAX_TAR_BYTES + 1)
    if len(tar) > MAX_TAR_BYTES:
        raise PublishError(
            f"the archive unpacks to a tar of more than {MAX_TAR_BYTES:,} bytes, the "
            "site's limit"
        )
    entries = 0
    offset = 0
    while offset + _TAR_BLOCK <= len(tar) and any(tar[offset : offset + _TAR_BLOCK]):
        entries += 1
        size = int(tar[offset + 124 : offset + 136].strip(b"\0 ") or b"0", 8)
        offset += _TAR_BLOCK + -(-size // _TAR_BLOCK) * _TAR_BLOCK
    if entries > MAX_ENTRIES:
        raise PublishError(
            f"the archive holds {entries:,} tar entries, over the site's limit of "
            f"{MAX_ENTRIES:,}"
        )
    with tarfile.open(fileobj=io.BytesIO(tar)) as members:
        for member in members.getmembers():
            if member.isfile() and member.size > MAX_FILE_BYTES:
                raise PublishError(
                    f"{member.name} is {member.size:,} bytes, over the site's limit "
                    f"of {MAX_FILE_BYTES:,} for one file"
                )


def archive_page_paths(archive: bytes) -> set[str]:
    """The URL path under `/docs` of every page in a published archive."""
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        return {
            page_path(member.name)
            for member in tar.getmembers()
            if member.isfile() and member.name.endswith(".md")
        }


def check_corpus(
    corpus: Corpus, *, required_pages: Sequence[str], baseline: Baseline
) -> list[Finding]:
    """The corpus checks the build runs, run again on the directory being published."""
    return check_site_files(
        corpus.root,
        required_pages=required_pages,
        redirects=corpus.redirects,
        baseline=baseline,
    )


def check_live_paths(
    corpus: Corpus, *, live_paths: Iterable[str], live_files: Iterable[str]
) -> list[Finding]:
    """An error for each page the live version serves that the new corpus neither
    holds nor redirects, and for each file it serves that the new corpus lacks."""
    pages = {page_path(name) for name in corpus.archived if name.endswith(".md")}
    return _dropped_live_urls(
        pages=pages,
        files=set(corpus.served),
        redirects=corpus.redirects,
        live_paths=live_paths,
        live_files=live_files,
    )


def _dropped_live_urls(
    *,
    pages: set[str],
    files: set[str],
    redirects: Iterable[Redirect],
    live_paths: Iterable[str],
    live_files: Iterable[str],
) -> list[Finding]:
    redirected = {redirect.source for redirect in redirects}
    findings = [
        Finding(
            Severity.ERROR,
            f"/docs/{path} is live and the new corpus drops it; add a redirect for it "
            "to redirects.yaml",
            path=path,
        )
        for path in sorted(set(live_paths) - pages - redirected)
    ]
    findings.extend(
        Finding(
            Severity.ERROR,
            f"/docs/{name} is live and the new corpus does not serve it",
            path=name,
        )
        for name in sorted(set(live_files) - files)
    )
    return findings


def read_pointer(bucket: Bucket) -> dict[str, object] | None:
    """The bucket's `current.json`, or `None` when nothing has been published.

    Raises:
        PublishError: the pointer is not a JSON object naming a version and an archive.
    """
    raw = bucket.read(POINTER)
    if raw is None:
        return None
    try:
        pointer = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise PublishError(f"{POINTER} is not JSON: {exc}") from exc
    if not (
        isinstance(pointer, dict)
        and isinstance(pointer.get("version"), str)
        and isinstance(pointer.get("archive"), str)
    ):
        raise PublishError(f"{POINTER} names no version and archive: {pointer!r}")
    return pointer


def live_page_paths(bucket: Bucket, pointer: dict[str, object]) -> set[str]:
    """The page paths of the version `pointer` names, read from its archive.

    Raises:
        PublishError: the archive is missing, its SHA-256 differs from the pointer's,
            or it is not a gzip tar.
    """
    archive_name = str(pointer["archive"])
    archive = bucket.read(archive_name)
    if archive is None:
        raise PublishError(f"{POINTER} names {archive_name}, which does not exist")
    if hashlib.sha256(archive).hexdigest() != pointer.get("sha256"):
        raise PublishError(f"{archive_name} does not match the SHA-256 in {POINTER}")
    try:
        return archive_page_paths(archive)
    except (tarfile.TarError, OSError) as exc:
        raise PublishError(f"{archive_name} is not a gzip tar: {exc}") from exc


def live_file_names(bucket: Bucket, pointer: dict[str, object]) -> set[str]:
    """The served files of the version `pointer` names, as names under `/docs`, listed
    from its `files` prefix.

    Raises:
        PublishError: the pointer names no `files` prefix.
    """
    prefix = pointer.get("files")
    if not isinstance(prefix, str):
        raise PublishError(f"{POINTER} names no files prefix: {pointer!r}")
    return {name.removeprefix(prefix) for name in bucket.names(prefix)}


def versions_to_prune(
    versions: Iterable[str],
    *,
    live: str,
    previous: str | None,
    keep: int,
    good: str | None = None,
) -> list[str]:
    """The versions to delete: all but the live one, the one it replaced, the newest
    others up to `keep` versions besides the live one, and the `good` one.

    Version ids start with the build's UTC time, so they sort by age. The `good`
    version is kept on top of the count, however old it is.
    """
    kept = {live} | ({previous} if previous else set())
    for version in sorted(set(versions) - kept, reverse=True):
        if len(kept) > keep:
            break
        kept.add(version)
    if good:
        kept.add(good)
    return sorted(set(versions) - kept)


def content_digest(
    *, archived: Mapping[str, bytes], served: Mapping[str, bytes]
) -> str:
    """The SHA-256 of what the site serves from a version.

    It covers every archived page, figure SVG and `meta.json` by name and bytes,
    `corpus.json` and the roadmap files without their build fields (`version`,
    `generated_at`, `generator_commit`), and every file under `files/`. Two builds of
    the same sources at different times, or from different dfo-docs commits that write
    the same files, share it.

    Args:
        archived: The archive's files by name: pages, figure SVGs, `meta.json`
            files, `corpus.json` and the roadmap files.
        served: The version's `files/` objects by name below `files/`.

    Raises:
        PublishError: `corpus.json` or a roadmap file is not a JSON object.
    """
    entries: list[tuple[str, str, str]] = []
    for name, data in archived.items():
        built = name == CORPUS_FILE or is_roadmap_file(name)
        served_bytes = _without_build_fields(name, data) if built else data
        entries.append(("archive", name, hashlib.sha256(served_bytes).hexdigest()))
    entries.extend(
        ("files", name, hashlib.sha256(data).hexdigest())
        for name, data in served.items()
    )
    return hashlib.sha256(json.dumps(sorted(entries)).encode()).hexdigest()


def _without_build_fields(name: str, data: bytes) -> bytes:
    try:
        meta = json.loads(data)
    except json.JSONDecodeError as exc:
        raise PublishError(f"{name} is not JSON: {exc}") from exc
    if not isinstance(meta, dict):
        raise PublishError(f"{name} is not a JSON object")
    kept = {key: value for key, value in meta.items() if key not in _BUILD_FIELDS}
    return json.dumps(kept, sort_keys=True).encode()


def corpus_digest(corpus: Corpus) -> str:
    """`content_digest` of a corpus on disk."""
    return content_digest(
        archived={name: (corpus.root / name).read_bytes() for name in corpus.archived},
        served={name: (corpus.root / name).read_bytes() for name in corpus.served},
    )


def publish_site_corpus(
    corpus: Corpus,
    bucket: Bucket,
    *,
    required_pages: Sequence[str],
    baseline: Baseline,
    keep: int = DEFAULT_KEEP,
    check_live: bool = True,
    rollback: bool = False,
    ignore_pause: bool = False,
    now: datetime | None = None,
) -> Published:
    """Check `corpus`, upload it as a new version, point `current.json` at it, and
    prune old versions.

    A version is complete in the bucket once its archive exists. When the bucket holds
    the version complete with the same archive bytes, only `current.json` is written;
    when `current.json` already names it, or names a version with the same
    `content_digest`, nothing is. A version without its archive is a partial upload,
    which this completes.

    Args:
        corpus: The site corpus to publish, from `read_corpus`.
        bucket: Where to publish.
        required_pages: The page paths in `required-pages.yaml`.
        baseline: The URLs in `baseline-urls.yaml`, checked on every publish.
        keep: How many versions to keep besides the live one. The version the live
            one replaced is always among them.
        check_live: Compare against the version `current.json` names. Turn it off
            only to replace a live version whose archive is missing or corrupt; the
            missing-page check and the same-content check do not run then.
        rollback: Publish a version older than the live one.
        ignore_pause: Publish while `paused.json` exists.
        now: The publish time, for tests.

    Raises:
        PublishingPausedError: the bucket holds `paused.json` and `ignore_pause` is
            off. Nothing is written.
        PublishError: a check failed, the archive passes one of the site's limits,
            the bucket holds the version with a different archive, it is older than
            the live one without `rollback`, or the live version cannot be read while
            `check_live` is on. Nothing is written.
    """
    if keep < 1:
        raise PublishError(f"keep must be at least 1, got {keep}")
    if not ignore_pause:
        _refuse_paused(bucket)
    archive = build_archive(corpus)
    _refuse_oversized(archive)
    digest = corpus_digest(corpus)
    pointer = _live_pointer(bucket, check_live=check_live)
    state = _target_state(bucket, corpus.version, archive=archive, pointer=pointer)
    if state is _State.LIVE:
        assert pointer is not None  # LIVE means the pointer names this version
        return Published(pointer, (), (), unchanged=True)

    findings = check_corpus(corpus, required_pages=required_pages, baseline=baseline)
    if check_live and pointer is not None and pointer.get("content_sha256") == digest:
        # The corpus checks ran first, so a changed `baseline-urls.yaml` or
        # `required-pages.yaml` is checked even when the content is unchanged. The live
        # version stands in for this build only while its archive is intact.
        if guard_failed(findings):
            raise CorpusRefusedError(findings)
        live_page_paths(bucket, pointer)
        return Published(pointer, (), (), unchanged=True)
    _refuse_older(corpus.version, pointer, rollback=rollback)
    if check_live and pointer is not None:
        findings.extend(
            check_live_paths(
                corpus,
                live_paths=live_page_paths(bucket, pointer),
                live_files=live_file_names(bucket, pointer),
            )
        )
    if guard_failed(findings):
        raise CorpusRefusedError(findings)

    uploaded: tuple[str, ...] = ()
    if state is _State.ABSENT:
        uploaded = _upload_version(
            bucket,
            corpus.version,
            served=corpus.served,
            read_served=lambda name: (corpus.root / name).read_bytes(),
            archive=archive,
            content_sha256=digest,
        )
    return _point_and_prune(
        bucket,
        corpus.version,
        archive=archive,
        content_sha256=digest,
        replaced=pointer,
        uploaded=uploaded,
        keep=keep,
        ignore_pause=ignore_pause,
        now=now,
    )


def promote_site_corpus(
    source: Bucket,
    target: Bucket,
    *,
    version: str,
    sha256: str,
    baseline: Baseline,
    keep: int = DEFAULT_KEEP,
    check_live: bool = True,
    rollback: bool = False,
    ignore_pause: bool = False,
    allow_unmarked: bool = False,
    now: datetime | None = None,
) -> Published:
    """Copy `version` from `source` into `target` unchanged, under the same version id,
    point `target`'s `current.json` at it, and prune `target`.

    `version` must be the one `source`'s `good.json` marks, with the same SHA-256, so
    only a version that passed its smoke test in `source` reaches `target`.
    `source`'s `current.json` is never read, so the version promoted is the one named,
    whatever `source` serves by then. `target` is handled as `publish_site_corpus`
    handles its bucket: a version already complete there with the same archive only
    moves the pointer, and a version its `current.json` already names is left as it is.

    Args:
        source: The bucket the version is promoted from (staging).
        target: The bucket it is promoted to (production).
        version: The version to promote.
        sha256: The SHA-256 its archive in `source` must have.
        baseline: The URLs in `baseline-urls.yaml`, checked on every promote.
        keep: As for `publish_site_corpus`, applied to `target`.
        check_live: As for `publish_site_corpus`, against `target`'s live version.
        rollback: Promote a version older than `target`'s live one.
        ignore_pause: Promote while `target` holds `paused.json`.
        allow_unmarked: Promote a version `source`'s `good.json` does not mark.
        now: The pointer's publish time, for tests.

    Raises:
        PublishingPausedError: `target` holds `paused.json` and `ignore_pause` is off.
        PublishError: `version` or `sha256` is malformed, `source`'s `good.json` marks
            another version or hash, or none, without `allow_unmarked`, `source` lacks
            the version's
            archive or holds it with another SHA-256, `target` holds the version with
            a different archive, it is older than `target`'s live one without
            `rollback`, or a baseline or live page or file would be dropped without a
            redirect. Nothing is written to `target`.
    """
    if keep < 1:
        raise PublishError(f"keep must be at least 1, got {keep}")
    if not _VERSION_RE.match(version):
        raise PublishError(f"malformed version: {version!r}")
    if not _SHA256_RE.match(sha256):
        raise PublishError(f"malformed SHA-256: {sha256!r}")
    if not ignore_pause:
        _refuse_paused(target)
    if not allow_unmarked:
        _refuse_unmarked(source, version=version, sha256=sha256)
    prefix = _version_prefix(version)
    archive = source.read(f"{prefix}{ARCHIVE_NAME}")
    if archive is None:
        raise PublishError(
            f"source version {version} is absent or incomplete: "
            f"{prefix}{ARCHIVE_NAME} is missing"
        )
    actual = hashlib.sha256(archive).hexdigest()
    if actual != sha256:
        raise PublishError(
            f"source {prefix}{ARCHIVE_NAME} has SHA-256 {actual}, not {sha256}"
        )
    _refuse_oversized(archive)
    archived = _archive_files(archive, version=version)
    pages, redirects = _archive_contents(archived, version=version)
    served = _bucket_files(source, version)
    files = set(served)
    digest = content_digest(archived=archived, served=served)

    pointer = _live_pointer(target, check_live=check_live)
    state = _target_state(target, version, archive=archive, pointer=pointer)
    if state is _State.LIVE:
        assert pointer is not None  # LIVE means the pointer names this version
        return Published(pointer, (), (), unchanged=True)
    _refuse_older(version, pointer, rollback=rollback)
    findings = check_baseline(baseline, pages=pages, files=files, redirects=redirects)
    if check_live and pointer is not None:
        findings.extend(
            _dropped_live_urls(
                pages=pages,
                files=files,
                redirects=redirects,
                live_paths=live_page_paths(target, pointer),
                live_files=live_file_names(target, pointer),
            )
        )
    if guard_failed(findings):
        raise CorpusRefusedError(findings)

    uploaded: tuple[str, ...] = ()
    if state is _State.ABSENT:
        uploaded = _upload_version(
            target,
            version,
            served=sorted(files),
            read_served=served.__getitem__,
            archive=archive,
            content_sha256=digest,
        )
    return _point_and_prune(
        target,
        version,
        archive=archive,
        content_sha256=digest,
        replaced=pointer,
        uploaded=uploaded,
        keep=keep,
        ignore_pause=ignore_pause,
        now=now,
    )


def mark_good(
    bucket: Bucket,
    *,
    version: str | None = None,
    sha256: str | None = None,
    now: datetime | None = None,
) -> dict[str, object]:
    """Write `good.json` naming `version` as verified, after checking its archive.

    Pruning keeps the version `good.json` names through any number of later
    publishes. A new mark replaces the old one.

    Args:
        bucket: The bucket holding the version.
        version: The version to mark; the one `current.json` names when absent.
        sha256: The SHA-256 the version's archive must have. The version's
            `version.json`, and for the live version `current.json`, are checked too.
        now: The marking time, for tests.

    Returns:
        The marker written.

    Raises:
        PublishError: the version is absent or incomplete, no SHA-256 is recorded or
            given for it, or its archive has another SHA-256.
    """
    if version is None:
        pointer = read_pointer(bucket)
        if pointer is None:
            raise PublishError(f"the bucket has no {POINTER}; name a --version")
        version = str(pointer["version"])
        if sha256 is None and isinstance(live_sha256 := pointer.get("sha256"), str):
            sha256 = live_sha256
    archive = _verified_archive(bucket, version, sha256=sha256)
    marker: dict[str, object] = {
        "version": version,
        "sha256": hashlib.sha256(archive).hexdigest(),
        "marked_at": _stamp(now),
    }
    _write_json(bucket, GOOD_MARKER, marker)
    return marker


def restore_version(
    bucket: Bucket,
    *,
    version: str,
    reason: str,
    sha256: str | None = None,
    now: datetime | None = None,
) -> Published:
    """Point `current.json` at `version`, already in the bucket, and pause publishing.

    The version's archive is checked against its recorded SHA-256 and read, and
    nothing is rebuilt. The missing-page and baseline checks do not run, so a restore
    can drop a page the release it undoes added. `paused.json` is written before
    `current.json`. Publish and promote check it when they start and again just before
    their own pointer write, so one that is uploading when the restore lands refuses
    instead of replacing the restored pointer. Only a publish whose last check ran in
    the moment between this function's two writes can still overwrite it, since the
    bucket offers no conditional write here. Nothing is pruned.

    Args:
        bucket: The bucket to restore.
        version: The version to serve.
        reason: Why, recorded in `paused.json`.
        sha256: The SHA-256 the version's archive must have. Required when the
            version has no `version.json`, as for versions published before it
            existed; `current.json`'s `previous_sha256` gives it for the previous one.
        now: The restore time, for tests.

    Returns:
        The pointer; `unchanged` when `current.json` already named the version.

    Raises:
        PublishError: the version is malformed, absent or incomplete, no SHA-256 is
            recorded or given for it, its archive has another SHA-256, or its archive
            cannot be read or names another version. Nothing is written.
    """
    if not _VERSION_RE.match(version):
        raise PublishError(f"malformed version: {version!r}")
    archive = _verified_archive(bucket, version, sha256=sha256)
    archived = _archive_files(archive, version=version)
    _archive_contents(archived, version=version)
    digest = content_digest(archived=archived, served=_bucket_files(bucket, version))
    pointer = _live_pointer(bucket, check_live=False)
    stamp = _stamp(now)

    _write_json(
        bucket,
        PAUSE_MARKER,
        {"version": version, "reason": reason, "paused_at": stamp},
    )
    if pointer is not None and pointer["version"] == version:
        return Published(pointer, (), (), unchanged=True)
    restored = _pointer(
        version, archive=archive, content_sha256=digest, replaced=pointer, stamp=stamp
    )
    _write_json(bucket, POINTER, restored)
    return Published(restored, (), ())


def resume_publishing(bucket: Bucket) -> dict[str, object] | None:
    """Delete `paused.json`, and return what it held; `None` when it did not exist."""
    marker = _read_json(bucket, PAUSE_MARKER)
    if marker is not None:
        bucket.delete(PAUSE_MARKER)
    return marker


def _refuse_unmarked(source: Bucket, *, version: str, sha256: str) -> None:
    good = _read_json(source, GOOD_MARKER)
    if good is None:
        raise PublishError(
            f"the source bucket has no {GOOD_MARKER}; mark the version that passed its "
            "smoke test with `dfo-docs-publish mark-good`, or pass --allow-unmarked"
        )
    if (good.get("version"), good.get("sha256")) != (version, sha256):
        raise PublishError(
            f"the source {GOOD_MARKER} marks {good.get('version')} "
            f"({good.get('sha256')}), not {version} ({sha256}); pass --allow-unmarked "
            "to promote it anyway"
        )


def _refuse_paused(bucket: Bucket) -> None:
    marker = _read_json(bucket, PAUSE_MARKER)
    if marker is not None:
        raise PublishingPausedError(marker)


def _read_json(bucket: Bucket, name: str) -> dict[str, object] | None:
    """The JSON object stored at `name`, or `None` when it does not exist.

    Raises:
        PublishError: the object is not a JSON object.
    """
    raw = bucket.read(name)
    if raw is None:
        return None
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise PublishError(f"{name} is not JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise PublishError(f"{name} is not a JSON object: {value!r}")
    return value


def _write_json(bucket: Bucket, name: str, value: Mapping[str, object]) -> None:
    bucket.write(
        name,
        (json.dumps(value, indent=2) + "\n").encode(),
        content_type="application/json",
    )


def _stamp(now: datetime | None) -> str:
    return (now or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _verified_archive(bucket: Bucket, version: str, *, sha256: str | None) -> bytes:
    """The archive of a complete `version`, after checking its SHA-256 against
    `sha256` and the version's `version.json`, whichever exist; at least one must.

    Raises:
        PublishError: the archive is missing, no SHA-256 is recorded or given, or the
            archive matches neither.
    """
    prefix = _version_prefix(version)
    archive_name = f"{prefix}{ARCHIVE_NAME}"
    archive = bucket.read(archive_name)
    if archive is None:
        raise PublishError(
            f"version {version} is absent or incomplete: {archive_name} is missing"
        )
    record = _read_json(bucket, f"{prefix}{VERSION_RECORD}")
    expected = {
        str(value)
        for value in (sha256, record.get("sha256") if record else None)
        if value is not None
    }
    if not expected:
        raise PublishError(
            f"no SHA-256 is recorded for {version}; pass --sha256 with its archive "
            f"hash (the sha256 or previous_sha256 of a {POINTER} that named it)"
        )
    actual = hashlib.sha256(archive).hexdigest()
    if expected != {actual}:
        raise PublishError(
            f"{archive_name} has SHA-256 {actual}, not {' or '.join(sorted(expected))}"
        )
    return archive


def _bucket_files(bucket: Bucket, version: str) -> dict[str, bytes]:
    """The version's `files/` objects by name below `files/`.

    Raises:
        PublishError: an object listed is gone when read.
    """
    prefix = f"{_version_prefix(version)}{FILES_DIR}"
    files: dict[str, bytes] = {}
    for name in bucket.names(prefix):
        data = bucket.read(name)
        if data is None:
            raise PublishError(f"{name} vanished while it was read")
        files[name.removeprefix(prefix)] = data
    return files


def _version_prefix(version: str) -> str:
    return f"{VERSIONS_PREFIX}{version}/"


class _State(Enum):
    """Where a version stands in the bucket it is published to."""

    ABSENT = "absent"  # no archive: nothing yet, or a partial upload
    COMPLETE = "complete"  # its archive is there with the same bytes
    LIVE = "live"  # complete, and `current.json` names it


def _target_state(
    bucket: Bucket,
    version: str,
    *,
    archive: bytes,
    pointer: dict[str, object] | None,
) -> _State:
    """Where `version`, with archive bytes `archive`, stands in `bucket`.

    Raises:
        PublishError: the bucket holds the version, or `current.json` names it, with
            another archive, which is a different build under the same version id.
    """
    sha256 = hashlib.sha256(archive).hexdigest()
    archive_name = f"{_version_prefix(version)}{ARCHIVE_NAME}"
    existing = (
        bucket.read(archive_name)
        if archive_name in bucket.names(archive_name)
        else None
    )
    named = pointer is not None and pointer["version"] == version
    if (existing is not None and hashlib.sha256(existing).hexdigest() != sha256) or (
        named and pointer is not None and pointer.get("sha256") != sha256
    ):
        raise PublishError(
            f"version {version} is already in the bucket with another archive; it is "
            "a different build under the same version id, and a version is never "
            "rewritten"
        )
    if existing is None:
        return _State.ABSENT
    return _State.LIVE if named else _State.COMPLETE


def _live_pointer(bucket: Bucket, *, check_live: bool) -> dict[str, object] | None:
    """The bucket's pointer. With `check_live` off, an unreadable pointer counts as
    none, so a broken live version can be replaced."""
    if check_live:
        return read_pointer(bucket)
    with contextlib.suppress(PublishError):
        return read_pointer(bucket)
    return None


def _refuse_older(
    version: str, pointer: dict[str, object] | None, *, rollback: bool
) -> None:
    """Refuse a version older than the live one, unless `rollback`. Version ids
    start with the build's UTC time, so they sort by age. The live version itself
    reaches here only when its archive is missing, and is let through to restore it."""
    live = _version_of(pointer)
    if live is not None and version < live and not rollback:
        raise PublishError(
            f"version {version} is older than the live version {live}; pass "
            "--rollback to publish it anyway"
        )


def _version_of(pointer: dict[str, object] | None) -> str | None:
    return str(pointer["version"]) if pointer is not None else None


def _archive_files(archive: bytes, *, version: str) -> dict[str, bytes]:
    """Every file in a published archive, by name.

    Raises:
        PublishError: the archive is not a gzip tar.
    """
    files: dict[str, bytes] = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
            for member in tar.getmembers():
                handle = tar.extractfile(member) if member.isfile() else None
                if handle is not None:
                    files[member.name] = handle.read()
    except (tarfile.TarError, OSError) as exc:
        raise PublishError(f"the archive of {version} cannot be read: {exc}") from exc
    return files


def _archive_contents(
    files: Mapping[str, bytes], *, version: str
) -> tuple[set[str], tuple[Redirect, ...]]:
    """The page paths and redirects of a published archive's files, whose
    `corpus.json` must name `version` and this publisher's contract version."""
    pages = {page_path(name) for name in files if name.endswith(".md")}
    try:
        meta = json.loads(files[CORPUS_FILE])
    except (KeyError, json.JSONDecodeError) as exc:
        raise PublishError(
            f"the archive of {version} holds no readable {CORPUS_FILE}: {exc}"
        ) from exc
    if not isinstance(meta, dict) or meta.get("version") != version:
        raise PublishError(
            f"the archive of {version} holds a {CORPUS_FILE} for another version"
        )
    if meta.get("contract_version") != CONTRACT_VERSION:
        raise PublishError(
            f"the archive of {version} has contract_version "
            f"{meta.get('contract_version')!r}; this publisher writes version "
            f"{CONTRACT_VERSION}"
        )
    return pages, _redirects(meta)


def _upload_version(
    bucket: Bucket,
    version: str,
    *,
    served: Sequence[str],
    read_served: Callable[[str], bytes],
    archive: bytes,
    content_sha256: str,
) -> tuple[str, ...]:
    """Write a version's files, then its `version.json`, then its archive, and return
    the names written.

    Objects a failed earlier run left under the version's prefix that this version
    does not hold are deleted first.
    """
    prefix = _version_prefix(version)
    archive_name = f"{prefix}{ARCHIVE_NAME}"
    record_name = f"{prefix}{VERSION_RECORD}"
    wanted = {f"{prefix}{FILES_DIR}{name}" for name in served} | {record_name}
    for leftover in sorted(set(bucket.names(prefix)) - wanted):
        bucket.delete(leftover)

    uploaded: list[str] = []
    for name in served:
        object_name = f"{prefix}{FILES_DIR}{name}"
        bucket.write(object_name, read_served(name), content_type=_content_type(name))
        uploaded.append(object_name)
    _write_json(
        bucket,
        record_name,
        {
            "version": version,
            "sha256": hashlib.sha256(archive).hexdigest(),
            "content_sha256": content_sha256,
        },
    )
    uploaded.append(record_name)
    bucket.write(archive_name, archive, content_type="application/gzip")
    uploaded.append(archive_name)
    return tuple(uploaded)


def _pointer(
    version: str,
    *,
    archive: bytes,
    content_sha256: str,
    replaced: dict[str, object] | None,
    stamp: str,
) -> dict[str, object]:
    """The `current.json` naming the complete `version`.

    `replaced` is the pointer being overwritten. Its version and archive hash become
    `previous` and `previous_sha256`, so the site can check the fallback archive.
    """
    prefix = _version_prefix(version)
    return {
        "contract_version": CONTRACT_VERSION,
        "version": version,
        "archive": f"{prefix}{ARCHIVE_NAME}",
        "sha256": hashlib.sha256(archive).hexdigest(),
        "content_sha256": content_sha256,
        "files": f"{prefix}{FILES_DIR}",
        "previous": _version_of(replaced),
        "previous_sha256": replaced.get("sha256") if replaced is not None else None,
        "published_at": stamp,
    }


def _point_and_prune(
    bucket: Bucket,
    version: str,
    *,
    archive: bytes,
    content_sha256: str,
    replaced: dict[str, object] | None,
    uploaded: tuple[str, ...],
    keep: int,
    ignore_pause: bool,
    now: datetime | None,
) -> Published:
    """Write `current.json` naming the complete `version`, then prune.

    `paused.json` is checked again just before the pointer write, so a restore that
    lands while the version uploads keeps its pointer. The uploaded version stays
    complete in the bucket.
    """
    if not ignore_pause:
        _refuse_paused(bucket)
    pointer = _pointer(
        version,
        archive=archive,
        content_sha256=content_sha256,
        replaced=replaced,
        stamp=_stamp(now),
    )
    _write_json(bucket, POINTER, pointer)
    pruned, warnings = _prune(
        bucket, live=version, previous=_version_of(replaced), keep=keep
    )
    return Published(pointer, uploaded, pruned, warnings)


_BUCKET_ERRORS = (PublishError, OSError, requests.RequestException)


def _prune(
    bucket: Bucket, *, live: str, previous: str | None, keep: int
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Delete complete versions beyond `keep`, and return the versions deleted and a
    warning for each failure.

    This runs after the pointer moved, so a failure is a warning and the version is
    published either way. Each version's archive goes last, so a version a failed
    delete leaves behind still counts as complete and the next publish prunes it.
    While `good.json` is absent or cannot be read, nothing is pruned, so the last
    version that passed its smoke test is never deleted before one is marked.
    """
    try:
        good = _read_json(bucket, GOOD_MARKER)
        names = bucket.names(VERSIONS_PREFIX)
    except _BUCKET_ERRORS as exc:
        return (), (f"could not read {GOOD_MARKER} or list versions to prune: {exc}",)
    if good is None:
        return (), (
            f"the bucket has no {GOOD_MARKER}, so nothing was pruned; run "
            "`dfo-docs-publish mark-good` after a version passes its smoke test",
        )
    if not isinstance(good_version := good.get("version"), str):
        return (), (f"{GOOD_MARKER} names no version, so nothing was pruned",)
    complete = {
        name.removeprefix(VERSIONS_PREFIX).removesuffix(f"/{ARCHIVE_NAME}")
        for name in names
        if name.endswith(f"/{ARCHIVE_NAME}")
        and name.count("/") == VERSIONS_PREFIX.count("/") + 1
    }
    pruned: list[str] = []
    warnings: list[str] = []
    for version in versions_to_prune(
        complete, live=live, previous=previous, keep=keep, good=good_version
    ):
        prefix = _version_prefix(version)
        archive_name = f"{prefix}{ARCHIVE_NAME}"
        doomed = [name for name in names if name.startswith(prefix)]
        doomed.sort(key=lambda name: name == archive_name)
        for name in doomed:
            try:
                bucket.delete(name)
            except _BUCKET_ERRORS as exc:
                warnings.append(f"could not delete {name} while pruning: {exc}")
                break
        else:
            pruned.append(version)
    return tuple(pruned), tuple(warnings)


def _content_type(name: str) -> str:
    return mimetypes.guess_type(name)[0] or "application/octet-stream"


_COMMANDS = ("promote", "mark-good", "restore", "resume")


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for `dfo-docs-publish`. Returns 0 on success and 1 on refusal.

    `dfo-docs-publish promote|mark-good|restore|resume ...` runs that command; any
    other arguments publish a site corpus directory. A publish to a paused bucket
    writes nothing, says why, and returns 0, so a scheduled run stays green; a paused
    promote returns 1.
    """
    args_list = list(sys.argv[1:] if argv is None else argv)
    command = args_list[0] if args_list[:1] and args_list[0] in _COMMANDS else None
    try:
        return _run(command, args_list[1:] if command else args_list)
    except CorpusRefusedError as exc:
        print(f"dfo-docs-publish: {exc}", file=sys.stderr)
        for finding in exc.findings:
            location = f" ({finding.path})" if finding.path else ""
            print(
                f"  [{finding.severity.value}] {finding.message}{location}",
                file=sys.stderr,
            )
        return 1
    except (PublishError, SiteChecksError) as exc:
        print(f"dfo-docs-publish: {exc}", file=sys.stderr)
        return 1


def _run(command: str | None, argv: Sequence[str]) -> int:
    match command:
        case "mark-good":
            return _mark_good_from_args(_parse_mark_good_args(argv))
        case "restore":
            return _restore_from_args(_parse_restore_args(argv))
        case "resume":
            return _resume_from_args(_parse_resume_args(argv))
        case "promote":
            args = _parse_promote_args(argv)
            published = promote_site_corpus(
                open_bucket(args.source),
                open_bucket(args.bucket),
                version=args.version,
                sha256=args.sha256,
                baseline=load_baseline((args.repo_root or Path.cwd()) / BASELINE_FILE),
                keep=args.keep,
                check_live=not args.no_live_check,
                rollback=args.rollback,
                ignore_pause=args.ignore_pause,
                allow_unmarked=args.allow_unmarked,
            )
            return _report(published, bucket=args.bucket, verb="Promoted")
        case _:
            args = _parse_args(argv)
            try:
                published = _publish_from_args(args)
            except PublishingPausedError as exc:
                print(f"dfo-docs-publish: nothing written: {exc}")
                _write_outputs(args.outputs, open_bucket(args.bucket))
                return 0
            _write_outputs(args.outputs, open_bucket(args.bucket))
            return _report(published, bucket=args.bucket, verb="Published")


def _report(published: Published, *, bucket: str, verb: str) -> int:
    pointer = published.pointer
    if published.unchanged:
        print(
            f"{bucket} already serves this content as {pointer['version']}; "
            "nothing written"
        )
        return 0
    print(f"{verb} {pointer['version']} to {bucket}")
    print(f"  objects written: {len(published.uploaded)} and {POINTER}")
    print(f"  previous: {pointer['previous']}")
    print(f"  pruned: {', '.join(published.pruned) or 'none'}")
    for warning in published.warnings:
        print(f"dfo-docs-publish: warning: {warning}", file=sys.stderr)
    return 0


def _write_outputs(path: Path | None, bucket: Bucket) -> None:
    """Append the bucket's live version and archive SHA-256 (`version`, `sha256`) and
    the version `good.json` marks and its SHA-256 (`good_version`, `good_sha256`, empty
    when nothing is marked) to `path` as `key=value` lines, the format of a GitHub
    Actions `$GITHUB_OUTPUT` file.

    Raises:
        PublishError: the bucket has no `current.json`, so there is no version to
            record.
    """
    if path is None:
        return
    pointer = read_pointer(bucket)
    if pointer is None:
        raise PublishError(
            f"the bucket has no {POINTER}; --outputs has nothing to record"
        )
    good = _read_json(bucket, GOOD_MARKER) or {}
    outputs = {
        "version": pointer["version"],
        "sha256": pointer.get("sha256", ""),
        "good_version": good.get("version", ""),
        "good_sha256": good.get("sha256", ""),
    }
    with path.open("a") as handle:
        handle.writelines(f"{key}={value}\n" for key, value in outputs.items())


def _publish_from_args(args: argparse.Namespace) -> Published:
    repo_root = args.repo_root or Path.cwd()
    corpus = read_corpus(args.site_out)
    if args.version is not None and args.version != corpus.version:
        raise PublishError(
            f"--version {args.version} differs from {CORPUS_FILE}'s {corpus.version}"
        )
    required_pages = load_required_pages(repo_root / REQUIRED_PAGES_FILE)
    baseline = load_baseline(repo_root / BASELINE_FILE)
    return publish_site_corpus(
        corpus,
        open_bucket(args.bucket),
        required_pages=required_pages,
        baseline=baseline,
        keep=args.keep,
        check_live=not args.no_live_check,
        rollback=args.rollback,
        ignore_pause=args.ignore_pause,
    )


def _mark_good_from_args(args: argparse.Namespace) -> int:
    bucket = open_bucket(args.bucket)
    if args.outputs is not None and read_pointer(bucket) is None:
        raise PublishError(
            f"the bucket has no {POINTER}; --outputs has nothing to record"
        )
    marker = mark_good(bucket, version=args.version, sha256=args.sha256)
    print(f"Marked {marker['version']} good in {args.bucket}; pruning keeps it")
    _write_outputs(args.outputs, bucket)
    return 0


def _restore_from_args(args: argparse.Namespace) -> int:
    published = restore_version(
        open_bucket(args.bucket),
        version=args.version,
        reason=args.reason,
        sha256=args.sha256,
    )
    pointer = published.pointer
    if published.unchanged:
        print(f"{args.bucket} already serves {pointer['version']}")
    else:
        print(f"Restored {pointer['version']} in {args.bucket}")
        print(f"  previous: {pointer['previous']}")
    print(
        f"  publishing is paused; run `dfo-docs-publish resume --bucket {args.bucket}`"
    )
    return 0


def _resume_from_args(args: argparse.Namespace) -> int:
    marker = resume_publishing(open_bucket(args.bucket))
    if marker is None:
        print(f"{args.bucket} was not paused")
    else:
        print(
            f"Resumed publishing to {args.bucket} (paused after restoring "
            f"{marker.get('version')})"
        )
    return 0


def _bucket_arg(parser: argparse.ArgumentParser, help_text: str) -> None:
    parser.add_argument("--bucket", required=True, help=help_text)


def _parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="dfo-docs-publish",
        description=(
            "Upload a site corpus to a docs bucket as a new version and point "
            "current.json at it."
        ),
        epilog=(
            "Other commands: `promote` copies a staged version to another bucket, "
            "`mark-good` marks a verified version, `restore` points current.json at "
            "a kept version and pauses publishing, and `resume` lifts the pause. Run "
            "`dfo-docs-publish <command> --help` for each."
        ),
    )
    parser.add_argument(
        "--site-out",
        type=Path,
        required=True,
        help="The site corpus a `dfo-docs-build --site-out` run wrote.",
    )
    _bucket_arg(parser, "gs://<bucket>, or a local directory (a path or file:// URL).")
    parser.add_argument(
        "--version",
        default=None,
        help=(
            "The version to publish. It must equal corpus.json's version, which is "
            "used when this is absent."
        ),
    )
    parser.add_argument(
        "--outputs",
        type=Path,
        default=None,
        help=(
            "Append the live version and its archive SHA-256, after the run, to this "
            "file as version=... and sha256=... lines (for $GITHUB_OUTPUT)."
        ),
    )
    _add_shared_args(parser)
    return parser.parse_args(argv)


def _parse_promote_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="dfo-docs-publish promote",
        description=(
            "Copy --version from the --from bucket into --bucket unchanged, after "
            "checking its archive's SHA-256, and point --bucket's current.json at it."
        ),
    )
    parser.add_argument(
        "--from",
        dest="source",
        required=True,
        help="The bucket to promote from: gs://<bucket>, or a local directory.",
    )
    _bucket_arg(
        parser, "The bucket to promote to: gs://<bucket>, or a local directory."
    )
    parser.add_argument("--version", required=True, help="The version to promote.")
    parser.add_argument(
        "--sha256",
        required=True,
        help="The SHA-256 the version's archive in the --from bucket must have.",
    )
    parser.add_argument(
        "--allow-unmarked",
        action="store_true",
        help=(
            f"Promote a version the --from bucket's {GOOD_MARKER} does not mark. "
            "Without it, the version and SHA-256 must be the marked ones."
        ),
    )
    _add_shared_args(parser)
    return parser.parse_args(argv)


def _parse_mark_good_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="dfo-docs-publish mark-good",
        description=(
            f"Write {GOOD_MARKER} naming a version that passed its smoke test. "
            "Pruning keeps that version."
        ),
    )
    _bucket_arg(parser, "gs://<bucket>, or a local directory.")
    parser.add_argument(
        "--version",
        default=None,
        help=f"The version to mark (default: the one {POINTER} names).",
    )
    parser.add_argument(
        "--sha256",
        default=None,
        help="The SHA-256 the version's archive must have.",
    )
    parser.add_argument(
        "--outputs",
        type=Path,
        default=None,
        help=(
            "After marking, append the live version, the marked version and their "
            "archive SHA-256s to this file as key=value lines ($GITHUB_OUTPUT)."
        ),
    )
    return parser.parse_args(argv)


def _parse_restore_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="dfo-docs-publish restore",
        description=(
            f"Point {POINTER} at a version already in the bucket, after checking its "
            f"archive's SHA-256, and write {PAUSE_MARKER} so publishing stops until "
            "`resume`. Nothing is rebuilt, and no page check runs."
        ),
    )
    _bucket_arg(parser, "gs://<bucket>, or a local directory.")
    parser.add_argument("--version", required=True, help="The version to serve.")
    parser.add_argument(
        "--reason", required=True, help=f"Why, recorded in {PAUSE_MARKER}."
    )
    parser.add_argument(
        "--sha256",
        default=None,
        help=(
            "The SHA-256 the version's archive must have. Required for a version "
            f"with no {VERSION_RECORD}."
        ),
    )
    return parser.parse_args(argv)


def _parse_resume_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="dfo-docs-publish resume",
        description=f"Delete {PAUSE_MARKER}, so publish and promote write again.",
    )
    _bucket_arg(parser, "gs://<bucket>, or a local directory.")
    return parser.parse_args(argv)


def _add_shared_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help=(
            f"Directory holding {REQUIRED_PAGES_FILE} and {BASELINE_FILE} (default: "
            "the current directory)."
        ),
    )
    parser.add_argument(
        "--keep",
        type=int,
        default=DEFAULT_KEEP,
        help=(
            "Versions to keep besides the live one (default: %(default)s). The "
            f"version the live one replaced and the one {GOOD_MARKER} names are "
            "always kept."
        ),
    )
    parser.add_argument(
        "--rollback",
        action="store_true",
        help=(
            "Allow a version older than the live one. Without it, a version not "
            "newer than the live one is refused."
        ),
    )
    parser.add_argument(
        "--no-live-check",
        action="store_true",
        help=(
            "Skip reading the live version. Use it only to replace a live version "
            "whose archive is missing or corrupt. The check that every live page "
            "keeps its URL does not run."
        ),
    )
    parser.add_argument(
        "--ignore-pause",
        action="store_true",
        help=f"Write even though the bucket holds {PAUSE_MARKER}.",
    )


if __name__ == "__main__":
    raise SystemExit(main())
