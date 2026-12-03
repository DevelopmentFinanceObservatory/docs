"""Publish a built site corpus to a docs bucket, as `docs/contracts/docs-corpus.md`
defines under "Published versions".

`publish_site_corpus` reads a `--site-out` directory, refuses it when a corpus check
fails or when a page the live version serves is gone without a redirect, and then writes
the version in an order that keeps a half-published version invisible: every file under
`versions/<version>/files/`, then `versions/<version>/corpus.tar.gz`, then `current.json`
at the bucket root. A failure before the pointer write leaves the site on the old
version. After the pointer moves, versions beyond the retention count are deleted,
always keeping the live version and the one it replaced.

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
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol
from urllib.parse import quote, unquote, urlparse

import google.auth
import requests
from google.auth.transport.requests import AuthorizedSession

from dfo_docs.guards import Finding, Severity, guard_failed
from dfo_docs.site_checks import (
    REQUIRED_PAGES_FILE,
    Redirect,
    SiteChecksError,
    check_site_files,
    load_required_pages,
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


class PublishError(RuntimeError):
    """The corpus cannot be published: it is malformed, already published, or the
    live version it would replace cannot be read."""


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
    """A Cloud Storage bucket through the JSON API."""

    def __init__(self, name: str, session: requests.Session) -> None:
        self.name = name
        self.session = session

    def read(self, name: str) -> bytes | None:
        response = self.session.get(
            f"{_GCS_API}/{self.name}/o/{quote(name, safe='')}",
            params={"alt": "media"},
            timeout=_TIMEOUT_SECONDS,
        )
        if response.status_code == 404:
            return None
        _raise_for_status(response)
        return response.content

    def write(self, name: str, data: bytes, *, content_type: str) -> None:
        response = self.session.post(
            f"{_GCS_UPLOAD}/{self.name}/o",
            params={"uploadType": "media", "name": name},
            data=data,
            headers={"Content-Type": content_type},
            timeout=_TIMEOUT_SECONDS,
        )
        _raise_for_status(response)

    def names(self, prefix: str) -> list[str]:
        found: list[str] = []
        params = {"prefix": prefix, "fields": "items(name),nextPageToken"}
        while True:
            response = self.session.get(
                f"{_GCS_API}/{self.name}/o", params=params, timeout=_TIMEOUT_SECONDS
            )
            _raise_for_status(response)
            body = response.json()
            found.extend(item["name"] for item in body.get("items", []))
            if not (token := body.get("nextPageToken")):
                return found
            params["pageToken"] = token

    def delete(self, name: str) -> None:
        response = self.session.delete(
            f"{_GCS_API}/{self.name}/o/{quote(name, safe='')}",
            timeout=_TIMEOUT_SECONDS,
        )
        _raise_for_status(response)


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
    """What a publish wrote and deleted."""

    pointer: dict[str, object]
    uploaded: tuple[str, ...]
    pruned: tuple[str, ...]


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
    redirects = tuple(
        Redirect(row["from"], row["to"]) for row in meta.get("redirects", [])
    )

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


def page_path(name: str) -> str:
    """The URL path of a page file: `x.md` and `x/index.md` are `x`, and the root
    `index.md` is the empty path."""
    stem = name.removesuffix(".md")
    if stem == "index":
        return ""
    return stem.removesuffix("/index")


def check_corpus(corpus: Corpus, *, required_pages: Sequence[str]) -> list[Finding]:
    """The corpus checks the build runs, run again on the directory being published."""
    return check_site_files(
        corpus.root, required_pages=required_pages, redirects=corpus.redirects
    )


def check_live_paths(corpus: Corpus, *, live_paths: Iterable[str]) -> list[Finding]:
    """An error for each page the live version serves that the new corpus neither
    holds nor redirects."""
    pages = {page_path(name) for name in corpus.archived if name.endswith(".md")}
    redirected = {redirect.source for redirect in corpus.redirects}
    return [
        Finding(
            Severity.ERROR,
            f"/docs/{path} is live and the new corpus drops it; add a redirect for it "
            "to redirects.yaml",
            path=path,
        )
        for path in sorted(set(live_paths) - pages - redirected)
    ]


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
    keep: int = DEFAULT_KEEP,
    check_live: bool = True,
    now: datetime | None = None,
) -> Published:
    """Check `corpus`, upload it as a new version, point `current.json` at it, and
    prune old versions.

    Args:
        corpus: The site corpus to publish, from `read_corpus`.
        bucket: Where to publish.
        required_pages: The page paths in `required-pages.yaml`.
        keep: How many versions to keep besides the live one. The version the live
            one replaced is always among them.
        check_live: Compare against the version `current.json` names. Turn it off
            only to replace a live version whose archive is missing or corrupt; the
            missing-page check does not run then.
        now: The publish time, for tests.

    Raises:
        PublishError: a check failed, the version is already in the bucket, or the
            live version cannot be read while `check_live` is on. Nothing is written.
    """
    if keep < 1:
        raise PublishError(f"keep must be at least 1, got {keep}")
    version_prefix = f"{VERSIONS_PREFIX}{corpus.version}/"
    if bucket.names(version_prefix):
        raise PublishError(
            f"{version_prefix} already exists; a version is never rewritten"
        )

    findings = check_corpus(corpus, required_pages=required_pages)
    previous: str | None = None
    if check_live:
        pointer = read_pointer(bucket)
        if pointer is not None:
            previous = str(pointer["version"])
            findings.extend(
                check_live_paths(corpus, live_paths=live_page_paths(bucket, pointer))
            )
    else:
        with contextlib.suppress(PublishError):
            pointer = read_pointer(bucket)
            previous = str(pointer["version"]) if pointer else None
    if guard_failed(findings):
        raise CorpusRefusedError(findings)

    uploaded: list[str] = []
    for name in corpus.served:
        object_name = f"{version_prefix}{FILES_DIR}{name}"
        bucket.write(
            object_name,
            (corpus.root / name).read_bytes(),
            content_type=_content_type(name),
        )
        uploaded.append(object_name)
    archive = build_archive(corpus)
    archive_name = f"{version_prefix}{ARCHIVE_NAME}"
    bucket.write(archive_name, archive, content_type="application/gzip")
    uploaded.append(archive_name)

    new_pointer: dict[str, object] = {
        "contract_version": CONTRACT_VERSION,
        "version": corpus.version,
        "archive": archive_name,
        "sha256": hashlib.sha256(archive).hexdigest(),
        "files": f"{version_prefix}{FILES_DIR}",
        "previous": previous,
        "published_at": (now or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    bucket.write(
        POINTER,
        (json.dumps(new_pointer, indent=2) + "\n").encode(),
        content_type="application/json",
    )

    names = bucket.names(VERSIONS_PREFIX)
    versions = {name.removeprefix(VERSIONS_PREFIX).split("/", 1)[0] for name in names}
    pruned = versions_to_prune(
        versions, live=corpus.version, previous=previous, keep=keep
    )
    doomed = {f"{VERSIONS_PREFIX}{version}/" for version in pruned}
    for name in names:
        if any(name.startswith(prefix) for prefix in doomed):
            bucket.delete(name)
    return Published(new_pointer, tuple(uploaded), tuple(pruned))


def _content_type(name: str) -> str:
    return mimetypes.guess_type(name)[0] or "application/octet-stream"


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for `dfo-docs-publish`. Returns 0 on publish and 1 on refusal."""
    args = _parse_args(argv)
    repo_root = args.repo_root or Path.cwd()
    try:
        corpus = read_corpus(args.site_out)
        if args.version is not None and args.version != corpus.version:
            raise PublishError(
                f"--version {args.version} differs from {CORPUS_FILE}'s "
                f"{corpus.version}"
            )
        required_pages = load_required_pages(repo_root / REQUIRED_PAGES_FILE)
        published = publish_site_corpus(
            corpus,
            open_bucket(args.bucket),
            required_pages=required_pages,
            keep=args.keep,
            check_live=not args.no_live_check,
        )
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
    print(f"Published {pointer['version']} to {args.bucket}")
    print(f"  objects written: {len(published.uploaded)} and {POINTER}")
    print(f"  previous: {pointer['previous']}")
    print(f"  pruned: {', '.join(published.pruned) or 'none'}")
    return 0


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="dfo-docs-publish",
        description=(
            "Upload a site corpus to a docs bucket as a new version and point "
            "current.json at it."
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
        "--repo-root",
        type=Path,
        default=None,
        help=f"Directory holding {REQUIRED_PAGES_FILE} (default: the current directory).",
    )
    parser.add_argument(
        "--no-live-check",
        action="store_true",
        help=(
            "Skip reading the live version. Use it only to replace a live version "
            "whose archive is missing or corrupt: the check that every live page "
            "keeps its URL does not run."
        ),
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    raise SystemExit(main())
