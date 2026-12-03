"""Publish a built site corpus to a docs bucket, as `docs/contracts/docs-corpus.md`
defines under "Published versions".

`publish_site_corpus` reads a `--site-out` directory, refuses it when a corpus check
fails, when a page or file that `baseline-urls.yaml` lists or the live version serves
is gone without a redirect, or when the version is older than the live one, and then
writes the version in an order that keeps a half-published version invisible: every file under `versions/<version>/files/`, then
`versions/<version>/corpus.tar.gz`, then `current.json` at the bucket root. A failure
before the pointer write leaves the site on the old version. After the pointer moves,
complete versions beyond the retention count are deleted, always keeping the live
version and the one it replaced; a failure there is reported as a warning, since the
publish has happened.

A version is complete once its archive exists, and a rerun picks up where a failed run
stopped. With no archive, the run uploads the version, completing a partial upload.
With the same archive bytes already there, it only writes `current.json`, which also
rolls back to a kept version. With `current.json` already naming the version, it
writes nothing. An archive with other bytes under the same version id is a different
build, and the run refuses it.

`promote_site_corpus` copies the version one bucket's `current.json` names (staging)
into another bucket (production), byte for byte and under the same version id, with the
same refusals and the same write order. The baseline check runs on every publish and
promote, including the first one to a bucket with no `current.json`.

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
from collections.abc import Callable, Iterable, Sequence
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
DEFAULT_KEEP = 2

_VERSION_RE = re.compile(r"^\d{8}T\d{6}Z-[0-9a-f]{7}$")
# The contract serves the skill zips and nothing else from `files/`. The prefix is the
# site's own origin, so a stray `.html` or `.svg` here would run with its sessions.
_SERVED_SUFFIXES = frozenset({".zip"})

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
    already named the version, and nothing was written."""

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
        elif path.suffix == ".md" or path.name == META_FILE or relative == CORPUS_FILE:
            archived.append(relative)
        elif path.suffix in _SERVED_SUFFIXES:
            served.append(relative)
        else:
            problems.append(f"{relative} is not a page, a meta.json, or a skill zip")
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
    """A gzip tar of the corpus's pages, `meta.json` files and `corpus.json`.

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
    versions: Iterable[str], *, live: str, previous: str | None, keep: int
) -> list[str]:
    """The versions to delete: all but the live one, the one it replaced, and the
    newest others up to `keep` versions besides the live one.

    Version ids start with the build's UTC time, so they sort by age.
    """
    kept = {live} | ({previous} if previous else set())
    for version in sorted(set(versions) - kept, reverse=True):
        if len(kept) > keep:
            break
        kept.add(version)
    return sorted(set(versions) - kept)


def publish_site_corpus(
    corpus: Corpus,
    bucket: Bucket,
    *,
    required_pages: Sequence[str],
    baseline: Baseline,
    keep: int = DEFAULT_KEEP,
    check_live: bool = True,
    rollback: bool = False,
    now: datetime | None = None,
) -> Published:
    """Check `corpus`, upload it as a new version, point `current.json` at it, and
    prune old versions.

    A version is complete in the bucket once its archive exists. When the bucket holds
    the version complete with the same archive bytes, only `current.json` is written;
    when `current.json` already names it, nothing is. A version without its archive is
    a partial upload, which this completes.

    Args:
        corpus: The site corpus to publish, from `read_corpus`.
        bucket: Where to publish.
        required_pages: The page paths in `required-pages.yaml`.
        baseline: The URLs in `baseline-urls.yaml`, checked on every publish.
        keep: How many versions to keep besides the live one. The version the live
            one replaced is always among them.
        check_live: Compare against the version `current.json` names. Turn it off
            only to replace a live version whose archive is missing or corrupt; the
            missing-page check does not run then.
        rollback: Publish a version older than the live one.
        now: The publish time, for tests.

    Raises:
        PublishError: a check failed, the bucket holds the version with a different
            archive, it is older than the live one without `rollback`, or the live
            version cannot be read while `check_live` is on. Nothing is written.
    """
    if keep < 1:
        raise PublishError(f"keep must be at least 1, got {keep}")
    archive = build_archive(corpus)
    pointer = _live_pointer(bucket, check_live=check_live)
    state = _target_state(bucket, corpus.version, archive=archive, pointer=pointer)
    if state is _State.LIVE:
        assert pointer is not None  # LIVE means the pointer names this version
        return Published(pointer, (), (), unchanged=True)

    findings = check_corpus(corpus, required_pages=required_pages, baseline=baseline)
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
        )
    return _point_and_prune(
        bucket,
        corpus.version,
        archive=archive,
        replaced=pointer,
        uploaded=uploaded,
        keep=keep,
        now=now,
    )


def promote_site_corpus(
    source: Bucket,
    target: Bucket,
    *,
    baseline: Baseline,
    keep: int = DEFAULT_KEEP,
    check_live: bool = True,
    rollback: bool = False,
    now: datetime | None = None,
) -> Published:
    """Copy the version `source`'s `current.json` names into `target` unchanged, under
    the same version id, point `target`'s `current.json` at it, and prune `target`.

    `target` is handled as `publish_site_corpus` handles its bucket: a version already
    complete there with the same archive only moves the pointer, and a version its
    `current.json` already names is left as it is.

    Args:
        source: The bucket whose live version is promoted (staging).
        target: The bucket it is promoted to (production).
        baseline: The URLs in `baseline-urls.yaml`, checked on every promote.
        keep: As for `publish_site_corpus`, applied to `target`.
        check_live: As for `publish_site_corpus`, against `target`'s live version.
        rollback: Promote a version older than `target`'s live one.
        now: The pointer's publish time, for tests.

    Raises:
        PublishError: `source` has no pointer, its version is incomplete or does not
            match the pointer, `target` holds the version with a different archive, it
            is older than `target`'s live one without `rollback`, or a baseline or
            live page or file would be dropped without a redirect. Nothing is written
            to `target`.
    """
    if keep < 1:
        raise PublishError(f"keep must be at least 1, got {keep}")
    source_pointer = read_pointer(source)
    if source_pointer is None:
        raise PublishError(f"the source bucket has no {POINTER}; nothing to promote")
    version = str(source_pointer["version"])
    if not _VERSION_RE.match(version):
        raise PublishError(
            f"the source {POINTER} names a malformed version: {version!r}"
        )
    if source_pointer.get("contract_version") != CONTRACT_VERSION:
        raise PublishError(
            f"the source {POINTER} has contract_version "
            f"{source_pointer.get('contract_version')!r}; this publisher writes "
            f"version {CONTRACT_VERSION}"
        )
    prefix = _version_prefix(version)
    if (
        source_pointer["archive"] != f"{prefix}{ARCHIVE_NAME}"
        or source_pointer.get("files") != f"{prefix}{FILES_DIR}"
    ):
        raise PublishError(
            f"the source {POINTER} names objects outside {prefix}: {source_pointer!r}"
        )
    archive = source.read(f"{prefix}{ARCHIVE_NAME}")
    if archive is None:
        raise PublishError(
            f"source version {version} is incomplete: {prefix}{ARCHIVE_NAME} is missing"
        )
    if hashlib.sha256(archive).hexdigest() != source_pointer.get("sha256"):
        raise PublishError(
            f"source {prefix}{ARCHIVE_NAME} does not match the SHA-256 in its {POINTER}"
        )
    pages, redirects = _archive_contents(archive, version=version)
    files_prefix = f"{prefix}{FILES_DIR}"
    files = {name.removeprefix(files_prefix) for name in source.names(files_prefix)}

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

    def read_served(name: str) -> bytes:
        data = source.read(f"{files_prefix}{name}")
        if data is None:
            raise PublishError(f"source {files_prefix}{name} vanished while promoting")
        return data

    uploaded: tuple[str, ...] = ()
    if state is _State.ABSENT:
        uploaded = _upload_version(
            target,
            version,
            served=sorted(files),
            read_served=read_served,
            archive=archive,
        )
    return _point_and_prune(
        target,
        version,
        archive=archive,
        replaced=pointer,
        uploaded=uploaded,
        keep=keep,
        now=now,
    )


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


def _archive_contents(
    archive: bytes, *, version: str
) -> tuple[set[str], tuple[Redirect, ...]]:
    """The page paths and redirects in a published archive, whose `corpus.json` must
    name `version`."""
    try:
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
            pages = {
                page_path(member.name)
                for member in tar.getmembers()
                if member.isfile() and member.name.endswith(".md")
            }
            member = tar.extractfile(CORPUS_FILE)
            meta = json.loads(member.read()) if member is not None else None
    except (tarfile.TarError, OSError, KeyError, json.JSONDecodeError) as exc:
        raise PublishError(f"the archive of {version} cannot be read: {exc}") from exc
    if not isinstance(meta, dict) or meta.get("version") != version:
        raise PublishError(
            f"the archive of {version} holds a {CORPUS_FILE} for another version"
        )
    return pages, _redirects(meta)


def _upload_version(
    bucket: Bucket,
    version: str,
    *,
    served: Sequence[str],
    read_served: Callable[[str], bytes],
    archive: bytes,
) -> tuple[str, ...]:
    """Write a version's files, then its archive, and return the names written.

    Objects a failed earlier run left under the version's prefix that this version
    does not hold are deleted first.
    """
    prefix = _version_prefix(version)
    archive_name = f"{prefix}{ARCHIVE_NAME}"
    wanted = {f"{prefix}{FILES_DIR}{name}" for name in served}
    for leftover in sorted(set(bucket.names(prefix)) - wanted):
        bucket.delete(leftover)

    uploaded: list[str] = []
    for name in served:
        object_name = f"{prefix}{FILES_DIR}{name}"
        bucket.write(object_name, read_served(name), content_type=_content_type(name))
        uploaded.append(object_name)
    bucket.write(archive_name, archive, content_type="application/gzip")
    uploaded.append(archive_name)
    return tuple(uploaded)


def _point_and_prune(
    bucket: Bucket,
    version: str,
    *,
    archive: bytes,
    replaced: dict[str, object] | None,
    uploaded: tuple[str, ...],
    keep: int,
    now: datetime | None,
) -> Published:
    """Write `current.json` naming the complete `version`, then prune.

    `replaced` is the pointer being overwritten. Its version and archive hash become
    `previous` and `previous_sha256`, so the site can check the fallback archive.
    """
    prefix = _version_prefix(version)
    previous = _version_of(replaced)
    pointer: dict[str, object] = {
        "contract_version": CONTRACT_VERSION,
        "version": version,
        "archive": f"{prefix}{ARCHIVE_NAME}",
        "sha256": hashlib.sha256(archive).hexdigest(),
        "files": f"{prefix}{FILES_DIR}",
        "previous": previous,
        "previous_sha256": replaced.get("sha256") if replaced is not None else None,
        "published_at": (now or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    bucket.write(
        POINTER,
        (json.dumps(pointer, indent=2) + "\n").encode(),
        content_type="application/json",
    )

    pruned, warnings = _prune(bucket, live=version, previous=previous, keep=keep)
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
    """
    try:
        names = bucket.names(VERSIONS_PREFIX)
    except _BUCKET_ERRORS as exc:
        return (), (f"could not list versions to prune: {exc}",)
    complete = {
        name.removeprefix(VERSIONS_PREFIX).removesuffix(f"/{ARCHIVE_NAME}")
        for name in names
        if name.endswith(f"/{ARCHIVE_NAME}")
        and name.count("/") == VERSIONS_PREFIX.count("/") + 1
    }
    pruned: list[str] = []
    warnings: list[str] = []
    for version in versions_to_prune(complete, live=live, previous=previous, keep=keep):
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


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for `dfo-docs-publish`. Returns 0 on publish and 1 on refusal.

    `dfo-docs-publish promote ...` promotes a bucket's live version to another
    bucket; any other arguments publish a site corpus directory.
    """
    args_list = list(sys.argv[1:] if argv is None else argv)
    promoting = args_list[:1] == ["promote"]
    try:
        if promoting:
            args = _parse_promote_args(args_list[1:])
            bucket = args.bucket
            published = promote_site_corpus(
                open_bucket(args.source),
                open_bucket(args.bucket),
                baseline=load_baseline((args.repo_root or Path.cwd()) / BASELINE_FILE),
                keep=args.keep,
                check_live=not args.no_live_check,
                rollback=args.rollback,
            )
        else:
            args = _parse_args(args_list)
            bucket = args.bucket
            published = _publish_from_args(args)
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

    pointer = published.pointer
    if published.unchanged:
        print(f"{pointer['version']} is already live in {bucket}; nothing written")
        return 0
    print(
        f"{'Promoted' if promoting else 'Published'} {pointer['version']} to {bucket}"
    )
    print(f"  objects written: {len(published.uploaded)} and {POINTER}")
    print(f"  previous: {pointer['previous']}")
    print(f"  pruned: {', '.join(published.pruned) or 'none'}")
    for warning in published.warnings:
        print(f"dfo-docs-publish: warning: {warning}", file=sys.stderr)
    return 0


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
    )


def _parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="dfo-docs-publish",
        description=(
            "Upload a site corpus to a docs bucket as a new version and point "
            "current.json at it."
        ),
        epilog=(
            "`dfo-docs-publish promote --from <bucket> --bucket <bucket>` copies the "
            "first bucket's live version to the second instead."
        ),
    )
    parser.add_argument(
        "--site-out",
        type=Path,
        required=True,
        help="The site corpus a `dfo-docs-build --site-out` run wrote.",
    )
    parser.add_argument(
        "--bucket",
        required=True,
        help="gs://<bucket>, or a local directory (a path or file:// URL).",
    )
    parser.add_argument(
        "--version",
        default=None,
        help=(
            "The version to publish. It must equal corpus.json's version, which is "
            "used when this is absent."
        ),
    )
    _add_shared_args(parser)
    return parser.parse_args(argv)


def _parse_promote_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="dfo-docs-publish promote",
        description=(
            "Copy the version the --from bucket's current.json names into --bucket "
            "unchanged, under the same version, and point --bucket's current.json "
            "at it."
        ),
    )
    parser.add_argument(
        "--from",
        dest="source",
        required=True,
        help="The bucket to promote from: gs://<bucket>, or a local directory.",
    )
    parser.add_argument(
        "--bucket",
        required=True,
        help="The bucket to promote to: gs://<bucket>, or a local directory.",
    )
    _add_shared_args(parser)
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
            "version the live one replaced is always kept."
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


if __name__ == "__main__":
    raise SystemExit(main())
