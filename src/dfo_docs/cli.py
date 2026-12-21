"""Argument parsing and the run sequence executed by both `scripts/build.py` and
`dfo-docs-build`.

Loads `roadmap/index.yaml` and every `roadmap/<track>.yaml` first and runs the
roadmap's own guards, since the roadmap reads local files and fetches nothing: a
roadmap error stops the run before any source is cloned. Then loads the registry and
hub, fetches every enabled `docs`- and `skill`-kind source, loads each docs source's
sidecar or each skill source's skills and checks it for drift, builds the corpus and
manifest into a staging area, runs the guards, and only then moves the staged output
into `--out`. With `--site-out`, the site corpus is built from the same pages, the
roadmap is written into it as `roadmap.json` and `roadmap/<track>.json`
(docs/contracts/docs-corpus.md, "Roadmap"), and it moves into place once its own
checks pass. Runs from the repository root; `sources.yaml`, `hub.yaml`, `roadmap/`,
and `content/hub/` are all read relative to the current directory, matching how the
README tells someone to invoke this.

Two properties this preserves from the modules it wires together. Nothing publishes
on failure: the corpus and manifest are written to a staging directory and moved into
`--out` only once every corpus check has passed, and the site corpus, roadmap
included, moves into `--site-out` only once its own checks pass as well. And one run
reports every problem in each stage it reaches. Nav-drift findings are collected
across every fetched source, and the guards run once against the whole build, rather
than either one stopping at the first thing it finds.

See `main` for the exit codes.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from importlib import resources
from pathlib import Path

from dfo_docs.assets import copy_assets
from dfo_docs.fetch import FetchError, fetch_all
from dfo_docs.guards import (
    Finding,
    check_directives,
    check_nav_drift,
    check_roadmap_categories,
    check_roadmap_entry_ids,
    check_roadmap_reverse_index,
    check_roadmap_track_ids,
    check_uniqueness,
    guard_failed,
)
from dfo_docs.manifest import ManifestError, build_pages, write_manifest
from dfo_docs.models import (
    FETCHED_KINDS,
    SCHEMA_VERSION,
    Manifest,
    Page,
    RoadmapTrackRef,
    Sidecar,
    Source,
    SourceKind,
)
from dfo_docs.normalise import NormaliseError
from dfo_docs.publish import PublishError, check_site_archive
from dfo_docs.registry import RegistryError, enabled_sources, load_hub, load_sources
from dfo_docs.roadmap import (
    RoadmapError,
    RoadmapTrackContent,
    load_roadmap,
    roadmap_documents,
)
from dfo_docs.sidecar import SidecarError, load_sidecar
from dfo_docs.site_checks import (
    BASELINE_FILE,
    REDIRECTS_FILE,
    REQUIRED_PAGES_FILE,
    SiteChecksError,
    load_baseline,
    load_redirects,
    load_required_pages,
    load_tabs,
)
from dfo_docs.site_corpus import (
    SiteCorpusError,
    build_site_corpus,
    check_site_out,
    publish_site_corpus,
)
from dfo_docs.skills import (
    SkillError,
    check_internal_dir,
    check_skill_drift,
    load_skills,
    skill_roots,
)

_SOURCES_FILE = "sources.yaml"
_HUB_FILE = "hub.yaml"
_HUB_CONTENT_DIR = "content/hub"
_HUB_CORPUS_NAME = "hub"
_CORPUS_DIR = "corpus"
_MANIFEST_FILE = "manifest.json"
_SCHEMA_DEST_FILE = "manifest.schema.json"
_SCHEMA_PACKAGE_DIR = "schema"
_SITE_STAGING_DIR = "site"

_ROADMAP_DIR = "roadmap"

_COMMIT_SHA = re.compile(r"[0-9a-f]{40}")


@dataclass(frozen=True)
class _Roadmap:
    """The loaded roadmap: the index in tab order, and each track's content by id."""

    index: tuple[RoadmapTrackRef, ...]
    tracks: Mapping[str, RoadmapTrackContent]


class SchemaError(RuntimeError):
    """A published schema is missing from the installed `dfo_docs` package.

    Every schema ships as package data under `dfo_docs/schema/`, loaded through
    `importlib.resources` rather than as a path relative to `--repo-root` or the
    current directory, so it resolves identically from a source checkout, an
    installed wheel, and any registry a caller points `--repo-root` at.
    """


def _load_schema_bytes(filename: str) -> bytes:
    traversable = resources.files("dfo_docs") / _SCHEMA_PACKAGE_DIR / filename
    try:
        return traversable.read_bytes()
    except FileNotFoundError as exc:
        raise SchemaError(
            f"{filename} is missing from the installed dfo_docs package; "
            "reinstall dfo-docs or check that pyproject.toml packages "
            f"{_SCHEMA_PACKAGE_DIR}/ as package data"
        ) from exc


def main(argv: Sequence[str] | None = None) -> int:
    """Run one build. Returns the process exit code.

    0 if the corpus and any site corpus published cleanly. 1 if the roadmap failed to
    load or its own guards found a `Severity.ERROR`, or if anything else failed
    before a source was fetched; nothing is published. 2 if the corpus failed: any
    finding is a `Severity.ERROR` (nav drift, a leaked directive, a duplicate id), or
    fetching or loading the registry failed outright; nothing is published. 3 if the
    corpus published and the site corpus `--site-out` asks for did not: a site
    corpus check found an error, its archive passes a site limit, or
    `required-pages.yaml`, `redirects.yaml` or `baseline-urls.yaml` could not be read.
    The roadmap reaches the site only inside the site corpus, so it publishes with
    exit 0 alone.
    """
    args = _parse_args(argv)
    repo_root = args.repo_root or Path.cwd()

    try:
        return _run(args, repo_root=repo_root)
    except (
        RegistryError,
        FetchError,
        SidecarError,
        SkillError,
        ManifestError,
        NormaliseError,
        SchemaError,
        RoadmapError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def _run(args: argparse.Namespace, *, repo_root: Path) -> int:
    """Check the roadmap, then build the corpus and the site corpus.

    A `RoadmapError` raised while loading the roadmap propagates to `main`'s
    catch-all and returns 1, as does a roadmap guard error: nothing has been fetched
    or written yet. Every exception the corpus stage can raise is caught here and
    returns 2.
    """
    roadmap = _check_roadmap(repo_root=repo_root)
    if roadmap is None:
        return 1

    try:
        return _run_corpus(args, repo_root=repo_root, roadmap=roadmap)
    except (
        RegistryError,
        FetchError,
        SidecarError,
        SkillError,
        ManifestError,
        NormaliseError,
        SchemaError,
        SiteCorpusError,
        SiteChecksError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


def _check_roadmap(*, repo_root: Path) -> _Roadmap | None:
    """Load and guard the roadmap. Returns it, or `None` when a guard found an error.

    `load_roadmap` raises `RoadmapError` on a missing `roadmap/` directory or
    malformed YAML, and `roadmap_documents` on a document that breaks its published
    schema; either propagates to `main`'s catch-all.
    """
    roadmap_dir = repo_root / _ROADMAP_DIR
    index, tracks = load_roadmap(roadmap_dir)

    findings: list[Finding] = []
    findings.extend(check_roadmap_track_ids(index, tracks))
    findings.extend(check_roadmap_reverse_index(roadmap_dir, index))
    findings.extend(check_roadmap_categories(tracks))
    findings.extend(check_roadmap_entry_ids(tracks))

    _report_roadmap(findings)
    if guard_failed(findings):
        return None
    # The documents the build will write, checked against the published schemas
    # before any source is fetched. Build fields take their final values later.
    roadmap_documents(
        index,
        tracks,
        generated_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        generator_commit=None,
    )
    print(f"Roadmap: {len(index)} track(s) checked.")
    return _Roadmap(index=index, tracks=tracks)


def _write_site_roadmap(
    roadmap: _Roadmap, site_dir: Path, *, manifest: Manifest
) -> None:
    """Write `roadmap.json` and each `roadmap/<track>.json` into the staged site
    corpus, with the build fields `corpus.json` carries."""
    documents = roadmap_documents(
        roadmap.index,
        roadmap.tracks,
        generated_at=manifest.generated_at,
        generator_commit=manifest.generator_commit,
    )
    for relative, payload in documents.items():
        path = site_dir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )


def _report_roadmap(findings: Sequence[Finding]) -> None:
    print("Roadmap findings:" if findings else "Roadmap findings: none")
    for finding in findings:
        location = f" ({finding.path})" if finding.path else ""
        print(f"  [{finding.severity.value}] {finding.message}{location}")


def _run_corpus(args: argparse.Namespace, *, repo_root: Path, roadmap: _Roadmap) -> int:
    """Publish the corpus and manifest.json, and the site corpus with the roadmap in
    it when `--site-out` is given. Returns 0, 2 or 3; see `main`."""
    if args.site_out is not None:
        check_site_out(args.site_out)
    sources = _pin_source_commits(
        load_sources(repo_root / _SOURCES_FILE), args.source_commit
    )
    hub = load_hub(repo_root / _HUB_FILE)
    disabled = {
        name: source.reason for name, source in sources.items() if not source.enabled
    }

    fetched_sources = {
        name: source
        for name, source in enabled_sources(sources).items()
        if source.kind in FETCHED_KINDS
    }

    with tempfile.TemporaryDirectory(prefix="dfo_docs-fetch-") as workdir:
        fetched = fetch_all(fetched_sources.values(), workdir=Path(workdir))

        findings: list[Finding] = []
        sidecars: dict[str, Sidecar] = {}
        for item in fetched:
            if item.source.kind is SourceKind.SKILL:
                findings.extend(check_internal_dir(item))
                findings.extend(check_skill_drift(item, load_skills(item)))
                continue
            sidecar = load_sidecar(item.repo_root, item.source)
            sidecars[item.source.name] = sidecar
            findings.extend(check_nav_drift(sidecar, item.source, item.repo_root))

        if guard_failed(findings):
            # A missing file would crash manifest.build_pages; stop here, before it is
            # ever called, so the report names every drifted source in one pass.
            _report(disabled=disabled, pages=(), findings=findings)
            return 2

        with tempfile.TemporaryDirectory(prefix="dfo_docs-stage-") as staging:
            # `staging_root` stands in for `--out` while the guards run. `Page.corpus_path`
            # is written as `corpus/<name>/<file>`, relative to wherever `corpus/` and
            # `manifest.json` sit side by side, which is `staging_root` here and `--out`
            # once published. `staging_corpus` is where build_pages physically writes.
            staging_root = Path(staging)
            staging_corpus = staging_root / _CORPUS_DIR
            staging_manifest = staging_root / _MANIFEST_FILE

            nav, pages = build_pages(
                sources,
                hub,
                fetched,
                repo_root=repo_root,
                hub_content_root=repo_root / _HUB_CONTENT_DIR,
                corpus_root=staging_corpus,
            )

            # One asset pass per fetched source, reusing the sidecar already loaded
            # above rather than reloading it (a skill source has none, and gets one
            # pass per root its skills are read from, each landing at the same corpus
            # directory its pages do), plus one for the hub's own content, which is
            # not itself a `Fetched` source and would otherwise never have its images
            # carried at all.
            for item in fetched:
                sidecar = sidecars.get(item.source.name)
                for root in (sidecar.docs_root,) if sidecar else skill_roots(item):
                    findings.extend(
                        copy_assets(
                            root,
                            staging_corpus / item.source.name,
                            source_name=item.source.name,
                        )
                    )
            findings.extend(
                copy_assets(
                    repo_root / _HUB_CONTENT_DIR,
                    staging_corpus / _HUB_CORPUS_NAME,
                    source_name=_HUB_CORPUS_NAME,
                )
            )

            manifest = Manifest(
                schema_version=SCHEMA_VERSION,
                generated_at=_generated_at(),
                generator_commit=_generator_commit(),
                nav=tuple(nav),
                pages=tuple(pages),
            )
            write_manifest(manifest, staging_manifest)
            (staging_root / _SCHEMA_DEST_FILE).write_bytes(
                _load_schema_bytes(_SCHEMA_DEST_FILE)
            )

            if not args.no_guards:
                findings.extend(
                    _run_guards(
                        manifest=manifest,
                        staging_root=staging_root,
                        staging_corpus=staging_corpus,
                    )
                )

            # The site corpus is built before the manifest corpus moves out of
            # staging, since it reads from there. Its own checks and errors gate only
            # the site corpus, so the manifest corpus publishes on its own findings.
            staging_site = staging_root / _SITE_STAGING_DIR
            site_findings: list[Finding] = []
            site_failed = False
            if args.site_out is not None:
                try:
                    site_findings = build_site_corpus(
                        manifest,
                        manifest_root=staging_root,
                        out_dir=staging_site,
                        root_title=hub.title or "",
                        tabs=load_tabs(repo_root / _HUB_FILE),
                        required_pages=load_required_pages(
                            repo_root / REQUIRED_PAGES_FILE
                        ),
                        redirects=load_redirects(repo_root / REDIRECTS_FILE),
                        baseline=load_baseline(repo_root / BASELINE_FILE),
                    )
                except (SiteCorpusError, SiteChecksError) as exc:
                    print(f"error: site corpus: {exc}", file=sys.stderr)
                    site_failed = True
                site_failed = site_failed or guard_failed(site_findings)
                if not site_failed:
                    _write_site_roadmap(roadmap, staging_site, manifest=manifest)
                    # The publish step refuses an archive past a site limit, so the
                    # build catches it too.
                    try:
                        check_site_archive(staging_site)
                    except PublishError as exc:
                        print(f"error: site corpus: {exc}", file=sys.stderr)
                        site_failed = True

            corpus_failed = guard_failed(findings)
            if not corpus_failed:
                _publish(staging_root, out_dir=args.out)
                if args.site_out is not None and not site_failed:
                    publish_site_corpus(staging_site, out_dir=args.site_out)

    _report(disabled=disabled, pages=pages, findings=[*findings, *site_findings])
    if corpus_failed:
        return 2
    return 3 if site_failed else 0


def _pin_source_commits(
    sources: Mapping[str, Source], overrides: Sequence[tuple[str, str]]
) -> dict[str, Source]:
    """Return `sources` with each `--source-commit` override pinned as `commit`.

    An override names a repository as sources.yaml's `repo` field does, compared
    case-insensitively, and pins every enabled `docs` or `skill` row for it. Raises
    `RegistryError` when no row names the repository, so a typo stops the build
    before anything is cloned. Prints a notice and changes nothing when every row
    for it is disabled or `kind: external`, since the build fetches none of them.
    """
    pinned = dict(sources)
    for repo, commit in overrides:
        rows = [
            name
            for name, source in sources.items()
            if source.repo.casefold() == repo.casefold()
        ]
        if not rows:
            raise RegistryError(
                f"--source-commit {repo}: no row in {_SOURCES_FILE} has repo {repo!r}"
            )
        fetched = [
            name
            for name in rows
            if sources[name].enabled and sources[name].kind in FETCHED_KINDS
        ]
        if not fetched:
            print(
                f"--source-commit {repo}: every row for it ({', '.join(rows)}) is "
                "disabled or kind: external, so the build fetches none of them and "
                "the override changes nothing."
            )
        for name in fetched:
            pinned[name] = replace(sources[name], commit=commit)
    return pinned


def _source_commit(value: str) -> tuple[str, str]:
    """Parse one `--source-commit OWNER/REPO=SHA` value into `(repo, sha)`."""
    repo, separator, commit = value.rpartition("=")
    if not separator or not repo:
        raise argparse.ArgumentTypeError(f"expected OWNER/REPO=SHA, got {value!r}")
    commit = commit.lower()
    if not _COMMIT_SHA.fullmatch(commit):
        raise argparse.ArgumentTypeError(
            f"{value!r}: the commit must be a full 40-character hex SHA"
        )
    return repo, commit


def _run_guards(
    *,
    manifest: Manifest,
    staging_root: Path,
    staging_corpus: Path,
) -> list[Finding]:
    findings: list[Finding] = []
    # check_directives resolves a page's corpus_path (e.g. "corpus/hub/index.md")
    # against staging_root, the directory corpus/ sits under, not staging_corpus,
    # which is corpus/ itself and would double that segment.
    findings.extend(check_directives(manifest.pages, corpus_root=staging_root))
    findings.extend(check_uniqueness(manifest))
    return findings


def _generated_at() -> str:
    """The current moment, UTC ISO 8601 with a `Z` suffix, second precision."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _generator_commit() -> str | None:
    """dfo-docs's own checked-out commit, or `None` when git is unavailable.

    Resolved from the `dfo_docs` package's own location on disk via
    `importlib.resources`, the same way `_load_schema_bytes` finds package data, so
    this reports dfo-docs's checkout regardless of what `--repo-root` points at.
    `generator_commit` is provenance, omitted entirely from the published manifest
    (see `manifest.write_manifest`) rather than faked when it cannot be resolved, as
    is the case for an installed wheel with no git checkout around it; the build
    proceeds either way.
    """
    package_root = Path(str(resources.files("dfo_docs")))
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=package_root,
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip()


def _publish(staging_root: Path, *, out_dir: Path) -> None:
    """Move the staged corpus, manifest, and schema into `out_dir`, replacing
    what was there.

    Nothing above this point in the corpus stage has touched `out_dir`'s corpus,
    manifest, or manifest schema. Every corpus write up to here lands in a staging
    directory that is discarded on a corpus failure. This is the only place a
    failed corpus build could still do damage, and it only runs once every corpus
    finding has already been checked and none of them is an error.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    corpus_dest = out_dir / _CORPUS_DIR
    manifest_dest = out_dir / _MANIFEST_FILE
    schema_dest = out_dir / _SCHEMA_DEST_FILE

    if corpus_dest.exists():
        shutil.rmtree(corpus_dest)
    shutil.move(str(staging_root / _CORPUS_DIR), str(corpus_dest))
    shutil.move(str(staging_root / _MANIFEST_FILE), str(manifest_dest))
    shutil.move(str(staging_root / _SCHEMA_DEST_FILE), str(schema_dest))


def _report(
    *,
    disabled: Mapping[str, str | None],
    pages: Sequence[Page],
    findings: Sequence[Finding],
) -> None:
    print("dfo-docs build report")

    if disabled:
        print("\nDisabled sources:")
        for name, reason in disabled.items():
            print(f"  {name}: {reason or 'no reason given'}")

    if pages:
        counts = Counter(page.kind.value for page in pages)
        print("\nPages by kind:")
        for kind in sorted(counts):
            print(f"  {kind}: {counts[kind]}")
        print(f"  total: {len(pages)}")

    print("\nFindings:" if findings else "\nFindings: none")
    for finding in findings:
        location = f" ({finding.path})" if finding.path else ""
        print(f"  [{finding.severity.value}] {finding.message}{location}")


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="dfo-docs-build",
        description="Fetch, normalise, and publish the aggregated documentation corpus.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(),
        help=(
            "Directory to publish corpus/, manifest.json, and manifest.schema.json "
            "into (default: the current directory)."
        ),
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help=(
            "Directory holding sources.yaml, hub.yaml, roadmap/, and "
            "content/hub (default: the current directory). Point it at a copy to try "
            "a registry change without editing the real one."
        ),
    )
    parser.add_argument(
        "--site-out",
        type=Path,
        default=None,
        help=(
            "Also write the corpus in the layout docs/contracts/docs-corpus.md "
            "defines, from the same pages and with the roadmap, into this directory, "
            "replacing it. It must be absent, empty, or an earlier site corpus."
        ),
    )
    parser.add_argument(
        "--source-commit",
        type=_source_commit,
        action="append",
        default=[],
        metavar="OWNER/REPO=SHA",
        help=(
            "Build every enabled row whose sources.yaml repo is OWNER/REPO (compared "
            "case-insensitively) at commit SHA, a full 40-character id, instead of "
            "its branch. The commit may be reachable only from a pull request ref. "
            "Repeatable. A repository no row names is an error."
        ),
    )
    parser.add_argument(
        "--no-guards",
        action="store_true",
        help=(
            "Skip the directive and uniqueness guards, for local iteration. The "
            "nav-drift check always runs regardless; it is not a guard you can opt out of."
        ),
    )
    return parser.parse_args(argv)
