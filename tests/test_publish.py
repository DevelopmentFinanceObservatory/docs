"""Tests for `publish`: the upload order, the refusals, and pruning, against an
in-memory bucket and a local directory standing in for one."""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import random
import tarfile
from pathlib import Path

import pytest
import requests

from dfo_docs.publish import (
    MAX_ARCHIVE_BYTES,
    MAX_ENTRIES,
    MAX_FILE_BYTES,
    POINTER,
    CorpusRefusedError,
    GcsBucket,
    LocalBucket,
    PublishError,
    PublishingPausedError,
    _refuse_oversized,
    build_archive,
    main,
    mark_good,
    promote_site_corpus,
    publish_site_corpus,
    read_corpus,
    restore_version,
    resume_publishing,
    versions_to_prune,
)
from dfo_docs.site_checks import Baseline

_PAGE = '---\nid: "x"\ntitle: "X"\n---\n\nText.\n'
_HOME = (
    '---\nid: "x"\ntitle: "X"\ntemplate: "home"\nhome: {"heading": "H", '
    '"jobs": [{"name": "N", "title": "T", "lede": "L", "pages": ["guide"]}], '
    '"connect": {"title": "T", "text": "X", "pages": []}}\n---\n\nText.\n'
)
_FIGURE = "tech-blog/figures/fig1.svg"
V1 = "20261201T060000Z-1111111"
V2 = "20261202T060000Z-2222222"
V3 = "20261203T060000Z-3333333"
V4 = "20261204T060000Z-4444444"
V0 = "20261130T060000Z-0000000"
V5 = "20261205T060000Z-5555555"
V6 = "20261206T060000Z-6666666"
_NO_BASELINE = Baseline(pages=(), files=())


class FakeBucket:
    """A dict of objects that records each write and can fail one object name."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.writes: list[str] = []
        self.fail_on: str | None = None
        self.fail_delete: str | None = None
        self.fail_list: str | None = None
        self.pause_on: str | None = None

    def read(self, name: str) -> bytes | None:
        return self.objects.get(name)

    def write(self, name: str, data: bytes, *, content_type: str) -> None:
        assert content_type
        if self.fail_on is not None and name.endswith(self.fail_on):
            raise PublishError(f"upload of {name} failed")
        self.writes.append(name)
        self.objects[name] = data
        if self.pause_on is not None and name.endswith(self.pause_on):
            # A restore landing while this write's publish is still running.
            self.objects["paused.json"] = b'{"version": "x", "reason": "r"}'

    def names(self, prefix: str) -> list[str]:
        if prefix == self.fail_list:
            raise PublishError(f"listing {prefix} failed")
        return sorted(name for name in self.objects if name.startswith(prefix))

    def delete(self, name: str) -> None:
        if self.fail_delete is not None and name.endswith(self.fail_delete):
            raise PublishError(f"delete of {name} failed")
        del self.objects[name]

    def versions(self) -> set[str]:
        return {name.split("/")[1] for name in self.names("versions/")}


def _corpus(
    root: Path,
    version: str,
    *,
    drop_guide: bool = False,
    drop_zip: bool = False,
    redirects: tuple[tuple[str, str], ...] = (),
    extra: dict[str, str] | None = None,
    content: str | None = None,
    roadmap_title: str = "A released dataset",
) -> Path:
    """A site corpus whose skill page carries `content`, the version by default, so
    each version serves different content unless a test gives two the same. Its
    roadmap files carry the version as their build fields, as a build writes them."""
    build = {"generated_at": version, "generator_commit": version[-7:]}
    files = {
        "index.md": _HOME,
        "meta.json": json.dumps(
            {
                "pages": ["index", "guide", "skills"],
                "tabs": [
                    {"title": "A", "icon": "note", "paths": ["guide", "skills"]},
                    {"title": "B", "icon": "edit", "paths": []},
                ],
            }
        ),
        "guide/index.md": _PAGE,
        "guide/meta.json": json.dumps({"pages": [] if drop_guide else ["one"]}),
        "skills/meta.json": json.dumps({"pages": ["alpha"]}),
        "skills/alpha.md": f"{_PAGE}{version if content is None else content}\n",
        "corpus.json": json.dumps(
            {
                "contract_version": 1,
                "version": version,
                "redirects": [{"from": s, "to": t} for s, t in redirects],
            }
        ),
        "roadmap.json": json.dumps(
            {
                "schema_version": 1,
                **build,
                "tracks": [
                    {"id": "data", "label": "Data", "file": "roadmap/data.json"}
                ],
            }
        ),
        "roadmap/data.json": json.dumps(
            {
                "schema_version": 1,
                **build,
                "track": "data",
                "categories": [],
                "entries": [
                    {
                        "id": "crs",
                        "title": roadmap_title,
                        "description": "Flows.",
                        "status": "released",
                        "released_on": "2026-10-14",
                    }
                ],
            }
        ),
        **({} if drop_guide else {"guide/one.md": _PAGE}),
        **(extra or {}),
    }
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    if not drop_zip:
        (root / "skills/alpha.zip").write_bytes(b"PK zip bytes")
    return root


def _publish(
    tmp_path: Path,
    bucket: FakeBucket,
    version: str,
    *,
    baseline: Baseline = _NO_BASELINE,
    **kwargs,
) -> dict:
    root = _corpus(tmp_path / version, version, **kwargs)
    return publish_site_corpus(
        read_corpus(root), bucket, required_pages=[""], baseline=baseline
    ).pointer


def test_writes_the_files_then_the_archive_then_the_pointer(tmp_path):
    bucket = FakeBucket()
    pointer = _publish(tmp_path, bucket, V1, extra={_FIGURE: "<svg/>"})

    assert bucket.writes == [
        f"versions/{V1}/files/skills/alpha.zip",
        f"versions/{V1}/version.json",
        f"versions/{V1}/corpus.tar.gz",
        POINTER,
    ]
    assert json.loads(bucket.objects[POINTER]) == pointer
    archive = bucket.objects[pointer["archive"]]
    assert pointer["sha256"] == hashlib.sha256(archive).hexdigest()
    assert pointer["files"] == f"versions/{V1}/files/"
    assert pointer["previous"] is None
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        assert sorted(tar.getnames()) == [
            "corpus.json",
            "guide/index.md",
            "guide/meta.json",
            "guide/one.md",
            "index.md",
            "meta.json",
            "roadmap.json",
            "roadmap/data.json",
            "skills/alpha.md",
            "skills/meta.json",
            _FIGURE,
        ]


@pytest.mark.parametrize(
    ("failing", "rerun_uploads"),
    [("alpha.zip", True), ("corpus.tar.gz", True), (POINTER, False)],
)
def test_a_failed_upload_leaves_the_pointer_unchanged_and_a_rerun_finishes(
    tmp_path, failing, rerun_uploads
):
    bucket = FakeBucket()
    _publish(tmp_path, bucket, V1)
    before = bucket.objects[POINTER]

    bucket.fail_on = failing
    bucket.objects[f"versions/{V2}/files/stale.zip"] = b"left by an earlier run"
    with pytest.raises(PublishError):
        _publish(tmp_path, bucket, V2)

    assert bucket.objects[POINTER] == before
    assert V1 in bucket.versions()

    # A version without its archive is a partial upload, which a rerun completes. A
    # version whose archive is there gets only its pointer.
    bucket.fail_on = None
    bucket.writes.clear()
    assert _publish(tmp_path, bucket, V2)["version"] == V2
    assert (bucket.writes != [POINTER]) == rerun_uploads
    assert bucket.names(f"versions/{V2}/") == [
        f"versions/{V2}/corpus.tar.gz",
        f"versions/{V2}/files/skills/alpha.zip",
        f"versions/{V2}/version.json",
    ]


def test_refuses_a_version_older_than_the_live_one_unless_rolling_back(tmp_path):
    bucket = FakeBucket()
    _publish(tmp_path, bucket, V2)
    corpus = read_corpus(_corpus(tmp_path / V1, V1))

    with pytest.raises(PublishError, match="older"):
        publish_site_corpus(corpus, bucket, required_pages=[], baseline=_NO_BASELINE)
    assert bucket.versions() == {V2}

    published = publish_site_corpus(
        corpus, bucket, required_pages=[], baseline=_NO_BASELINE, rollback=True
    )
    assert (published.pointer["version"], published.pointer["previous"]) == (V1, V2)


def test_rolls_back_to_a_kept_version_by_moving_the_pointer(tmp_path):
    bucket = FakeBucket()
    for version in (V1, V2):
        _publish(tmp_path, bucket, version)
    bucket.writes.clear()

    published = publish_site_corpus(
        read_corpus(tmp_path / V1),
        bucket,
        required_pages=[],
        baseline=_NO_BASELINE,
        rollback=True,
    )

    assert bucket.writes == [POINTER]
    assert published.uploaded == ()
    assert (published.pointer["version"], published.pointer["previous"]) == (V1, V2)


def test_a_failed_prune_warns_after_the_pointer_moves(tmp_path):
    bucket = FakeBucket()
    _publish(tmp_path, bucket, V1)
    mark_good(bucket)
    for version in (V2, V3):
        _publish(tmp_path, bucket, version)

    bucket.fail_delete = "alpha.zip"
    published = publish_site_corpus(
        read_corpus(_corpus(tmp_path / V4, V4)),
        bucket,
        required_pages=[],
        baseline=_NO_BASELINE,
        keep=1,
    )
    assert json.loads(bucket.objects[POINTER])["version"] == V4
    assert published.pruned == ()
    assert len(published.warnings) == 1
    # The archive goes last, so the version stays complete for the next prune.
    assert f"versions/{V2}/corpus.tar.gz" in bucket.objects

    bucket.fail_delete = None
    bucket.fail_list = "versions/"
    corpus = read_corpus(_corpus(tmp_path / V5, V5))
    published = publish_site_corpus(
        corpus, bucket, required_pages=[], baseline=_NO_BASELINE
    )
    assert published.pointer["version"] == V5
    assert len(published.warnings) == 1


def test_prunes_only_complete_versions(tmp_path):
    bucket = FakeBucket()
    bucket.objects[f"versions/{V0}/files/skills/alpha.zip"] = b"partial"
    _publish(tmp_path, bucket, V1)
    mark_good(bucket)
    for version in (V2, V3, V4, V5):
        _publish(tmp_path, bucket, version)
    assert bucket.versions() == {V0, V1, V3, V4, V5}


def test_names_the_replaced_version_and_its_hash_as_previous(tmp_path):
    bucket = FakeBucket()
    first = _publish(tmp_path, bucket, V1)
    assert first["previous_sha256"] is None
    second = _publish(tmp_path, bucket, V2)
    assert (second["previous"], second["previous_sha256"]) == (V1, first["sha256"])


def test_keeps_the_live_version_the_previous_two_and_the_good_one(tmp_path):
    bucket = FakeBucket()
    _publish(tmp_path, bucket, V0)
    mark_good(bucket)
    for version in (V1, V2, V3, V4):
        _publish(tmp_path, bucket, version)

    assert bucket.versions() == {V0, V2, V3, V4}
    assert not bucket.names(f"versions/{V1}/")


def test_prunes_nothing_until_a_version_is_marked_good(tmp_path):
    bucket = FakeBucket()
    for version in (V1, V2, V3):
        _publish(tmp_path, bucket, version)
    published = publish_site_corpus(
        read_corpus(_corpus(tmp_path / V4, V4)),
        bucket,
        required_pages=[],
        baseline=_NO_BASELINE,
        keep=1,
    )

    assert (published.pruned, len(published.warnings)) == ((), 1)
    assert bucket.versions() == {V1, V2, V3, V4}


@pytest.mark.parametrize(
    ("versions", "live", "previous", "keep", "pruned"),
    [
        ([V1, V2, V3, V4], V4, V3, 2, [V1]),
        ([V1, V2, V3, V4], V4, V3, 1, [V1, V2]),
        # After a rollback the live version is older than the one it replaced, and
        # both stay whatever their age.
        ([V1, V2, V3, V4], V1, V4, 1, [V2, V3]),
        ([V1], V1, None, 2, []),
        # The version marked good stays on top of the count, however old.
        ([V0, V1, V2, V3, V4], V4, V3, 1, [V1, V2]),
    ],
)
def test_versions_to_prune(versions, live, previous, keep, pruned):
    good = V0 if V0 in versions else None
    assert (
        versions_to_prune(versions, live=live, previous=previous, keep=keep, good=good)
        == pruned
    )


@pytest.mark.parametrize(
    ("drop", "dropped"),
    [({"drop_guide": True}, "guide/one"), ({"drop_zip": True}, "skills/alpha.zip")],
)
def test_refuses_a_live_page_or_file_that_disappears_without_a_redirect(
    tmp_path, drop, dropped
):
    bucket = FakeBucket()
    _publish(tmp_path, bucket, V1)
    before = dict(bucket.objects)

    with pytest.raises(CorpusRefusedError) as refused:
        _publish(tmp_path, bucket, V2, **drop)

    assert [finding.path for finding in refused.value.findings] == [dropped]
    assert bucket.objects == before


_BASELINE = Baseline(pages=("", "guide/one"), files=("skills/alpha.zip",))


@pytest.mark.parametrize("promote", [False, True])
@pytest.mark.parametrize(
    ("corpus", "dropped"),
    [
        ({"drop_guide": True}, ["guide/one"]),
        ({"drop_guide": True, "redirects": (("guide/one", "guide"),)}, []),
        ({"drop_zip": True}, ["skills/alpha.zip"]),
    ],
)
def test_the_first_publish_to_an_empty_bucket_keeps_every_baseline_url(
    tmp_path, promote, corpus, dropped
):
    target, staging = FakeBucket(), FakeBucket()
    root = _corpus(tmp_path / V1, V1, **corpus)
    if promote:
        publish_site_corpus(
            read_corpus(root), staging, required_pages=[], baseline=_NO_BASELINE
        )

    def run():
        if promote:
            return _promote(staging, target, baseline=_BASELINE)
        return publish_site_corpus(
            read_corpus(root), target, required_pages=[], baseline=_BASELINE
        )

    if not dropped:
        assert run().pointer["version"] == V1
        return
    with pytest.raises(CorpusRefusedError) as refused:
        run()
    assert [finding.path for finding in refused.value.findings] == dropped
    assert target.objects == {}


def test_publishes_a_dropped_page_that_has_a_redirect(tmp_path):
    bucket = FakeBucket()
    _publish(tmp_path, bucket, V1)
    pointer = _publish(
        tmp_path, bucket, V2, drop_guide=True, redirects=(("guide/one", "guide"),)
    )
    assert pointer["version"] == V2


def test_refuses_a_corpus_that_fails_the_site_checks(tmp_path):
    bucket = FakeBucket()
    with pytest.raises(CorpusRefusedError):
        _publish(tmp_path, bucket, V1, extra={"guide/one.md": _PAGE + "<div>x</div>\n"})
    assert bucket.objects == {}


def test_refuses_when_the_live_archive_is_corrupt_unless_told_to_skip(tmp_path):
    bucket = FakeBucket()
    pointer = _publish(tmp_path, bucket, V1)
    bucket.objects[pointer["archive"]] = b"not a tar"
    corpus = read_corpus(_corpus(tmp_path / V2, V2))

    with pytest.raises(PublishError):
        publish_site_corpus(corpus, bucket, required_pages=[], baseline=_NO_BASELINE)
    assert json.loads(bucket.objects[POINTER])["version"] == V1

    published = publish_site_corpus(
        corpus, bucket, required_pages=[], baseline=_NO_BASELINE, check_live=False
    )
    assert published.pointer["previous"] == V1


def test_republishing_the_live_version_writes_nothing(tmp_path):
    bucket = FakeBucket()
    _publish(tmp_path, bucket, V1)
    before, bucket.writes = dict(bucket.objects), []

    published = publish_site_corpus(
        read_corpus(tmp_path / V1), bucket, required_pages=[], baseline=_NO_BASELINE
    )

    assert published.unchanged
    assert bucket.writes == []
    assert bucket.objects == before


def test_hourly_builds_of_the_same_content_leave_one_version(tmp_path):
    bucket = FakeBucket()
    first = _publish(tmp_path, bucket, V1, content="same")
    before, bucket.writes = dict(bucket.objects), []

    for version in (V2, V3):
        published = publish_site_corpus(
            read_corpus(_corpus(tmp_path / version, version, content="same")),
            bucket,
            required_pages=[],
            baseline=_NO_BASELINE,
        )
        assert published.unchanged
        assert published.pointer == first

    assert bucket.writes == []
    assert bucket.objects == before
    assert bucket.versions() == {V1}
    # Different content publishes as before, a roadmap change included.
    assert _publish(tmp_path, bucket, V4, content="changed")["version"] == V4
    changed = _publish(tmp_path, bucket, V5, content="changed", roadmap_title="Other")
    assert changed["version"] == V5
    # A figure SVG counts in the digest like a page.
    figure = _publish(
        tmp_path,
        bucket,
        V6,
        content="changed",
        roadmap_title="Other",
        extra={_FIGURE: "<svg/>"},
    )
    assert figure["version"] == V6


def test_unchanged_content_still_meets_a_new_baseline(tmp_path):
    bucket = FakeBucket()
    _publish(tmp_path, bucket, V1, content="same")
    corpus = read_corpus(_corpus(tmp_path / V2, V2, content="same"))

    with pytest.raises(CorpusRefusedError) as refused:
        publish_site_corpus(
            corpus,
            bucket,
            required_pages=[],
            baseline=Baseline(pages=("gone",), files=()),
        )
    assert [finding.path for finding in refused.value.findings] == ["gone"]


@pytest.mark.parametrize("live", [True, False])
def test_refuses_another_build_under_a_published_version_id(tmp_path, live):
    bucket = FakeBucket()
    _publish(tmp_path, bucket, V1)
    if not live:
        _publish(tmp_path, bucket, V2)
    before = dict(bucket.objects)
    other = _corpus(tmp_path / "other", V1, extra={"guide/one.md": _PAGE + "More.\n"})

    with pytest.raises(PublishError, match="another archive"):
        publish_site_corpus(
            read_corpus(other),
            bucket,
            required_pages=[],
            baseline=_NO_BASELINE,
            rollback=True,
        )
    assert bucket.objects == before


@pytest.mark.parametrize(
    "redirects",
    [[{"from": "a"}], [["a", "b"]], {"from": "a", "to": "b"}],
)
def test_refuses_a_malformed_redirect_in_corpus_json(tmp_path, redirects):
    root = _corpus(tmp_path / V1, V1)
    meta = json.loads((root / "corpus.json").read_text())
    (root / "corpus.json").write_text(json.dumps({**meta, "redirects": redirects}))
    with pytest.raises(PublishError, match="redirect"):
        read_corpus(root)


@pytest.mark.parametrize("name", ["skills/page.html", "notes.json", "roadmap/a/b.json"])
def test_refuses_a_file_the_contract_does_not_serve(tmp_path, name):
    root = _corpus(tmp_path / V1, V1, extra={name: "{}"})
    with pytest.raises(PublishError, match="contract refuses"):
        read_corpus(root)


def _megabyte_files(count: int, *, random_bytes: bool = False) -> dict[str, bytes]:
    """`count` figure files of 1 MiB each, the most the site takes in one file."""
    source = random.Random(0)
    return {
        f"skills/big-{index}.svg": (
            source.randbytes(1024 * 1024) if random_bytes else b"x" * 1024 * 1024
        )
        for index in range(count)
    }


@pytest.mark.parametrize(
    ("files", "error"),
    [
        ({"skills/big.svg": b"x" * (1024 * 1024 + 1)}, "for one file"),
        (_megabyte_files(6, random_bytes=True), "the archive is"),
        (_megabyte_files(21), "unpacks to a tar"),
        ({f"skills/p{index}.svg": b"" for index in range(3000)}, "tar entries"),
        # A name over 100 bytes takes a PAX header of its own, which the site counts.
        (
            {f"skills/{'n' * 100}{index}.svg": b"" for index in range(1500)},
            "tar entries",
        ),
    ],
    ids=["one-file", "compressed", "unpacked", "entries", "pax-entries"],
)
@pytest.mark.parametrize("route", ["publish", "promote"])
def test_refuses_an_archive_past_a_site_limit(tmp_path, files, error, route):
    root = _corpus(tmp_path / V1, V1)
    for name, data in files.items():
        (root / name).write_bytes(data)
    corpus = read_corpus(root)
    target = FakeBucket()
    with pytest.raises(PublishError, match=error):
        if route == "publish":
            publish_site_corpus(
                corpus, target, required_pages=[], baseline=_NO_BASELINE
            )
        else:
            # A staging version built by a publisher without the check.
            archive = build_archive(corpus)
            staging = FakeBucket()
            staging.objects[f"versions/{V1}/corpus.tar.gz"] = archive
            promote_site_corpus(
                staging,
                target,
                version=V1,
                sha256=hashlib.sha256(archive).hexdigest(),
                baseline=_NO_BASELINE,
                allow_unmarked=True,
            )
    assert target.writes == []


def _gzip_tar(sizes: list[int]) -> bytes:
    """A gzip tar of one file per size, each filled with one byte."""
    buffer = io.BytesIO()
    with (
        gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0) as compressed,
        tarfile.open(fileobj=compressed, mode="w") as tar,
    ):
        for index, size in enumerate(sizes):
            info = tarfile.TarInfo(f"f{index}")
            info.size = size
            tar.addfile(info, io.BytesIO(b"x" * size))
    return buffer.getvalue()


# 19 files of 1 MiB and a filler of 2,026 blocks of 512 bytes fill a tar of 20 MiB to
# the byte. Each file takes a header block and its data, and the end marker two blocks.
_FULL_TAR_SIZES = [1024 * 1024] * 19 + [2026 * 512]


@pytest.mark.parametrize(
    ("archive", "error"),
    [
        (_gzip_tar([MAX_FILE_BYTES]), None),
        (_gzip_tar([MAX_FILE_BYTES + 1]), "for one file"),
        (_gzip_tar(_FULL_TAR_SIZES), None),
        (_gzip_tar([*_FULL_TAR_SIZES[:-1], 2027 * 512]), "unpacks to a tar"),
        (_gzip_tar([0] * MAX_ENTRIES), None),
        (_gzip_tar([0] * (MAX_ENTRIES + 1)), "tar entries"),
        # Bytes after the end of the gzip stream add to the archive's length alone.
        (_gzip_tar([0]).ljust(MAX_ARCHIVE_BYTES, b"\0"), None),
        (_gzip_tar([0]).ljust(MAX_ARCHIVE_BYTES + 1, b"\0"), "the archive is"),
    ],
    ids=[
        "file-at-limit",
        "file-over",
        "tar-at-limit",
        "tar-over",
        "entries-at-limit",
        "entries-over",
        "archive-at-limit",
        "archive-over",
    ],
)
def test_an_archive_on_a_site_limit_passes_and_one_byte_past_is_refused(archive, error):
    if error is None:
        _refuse_oversized(archive)
    else:
        with pytest.raises(PublishError, match=error):
            _refuse_oversized(archive)


def test_cli_publishes_to_a_local_directory(tmp_path):
    (tmp_path / "baseline-urls.yaml").write_text("pages: []\nfiles: []\n")
    (tmp_path / "required-pages.yaml").write_text("pages:\n  - path: guide/one\n")
    site = _corpus(tmp_path / "site", V1)
    bucket_dir = tmp_path / "bucket"

    code = main(
        [
            "--site-out",
            str(site),
            "--bucket",
            f"file://{bucket_dir}",
            "--repo-root",
            str(tmp_path),
        ]
    )

    assert code == 0
    pointer = json.loads(LocalBucket(bucket_dir).read(POINTER) or b"")
    assert pointer["version"] == V1
    assert (bucket_dir / pointer["files"] / "skills/alpha.zip").is_file()
    assert (
        main(["--site-out", str(site), "--bucket", str(bucket_dir), "--version", V2])
        == 1
    )


def test_pruning_keeps_the_version_marked_good(tmp_path):
    bucket = FakeBucket()
    _publish(tmp_path, bucket, V0)
    with pytest.raises(PublishError, match="SHA-256"):
        mark_good(bucket, sha256="0" * 64)
    assert mark_good(bucket)["version"] == V0

    for version in (V1, V2, V3, V4):
        root = _corpus(tmp_path / version, version)
        publish_site_corpus(
            read_corpus(root), bucket, required_pages=[], baseline=_NO_BASELINE, keep=1
        )

    assert bucket.versions() == {V0, V3, V4}


def test_marks_the_live_version_when_the_pointer_has_no_hash(tmp_path):
    bucket = FakeBucket()
    _publish(tmp_path, bucket, V1)
    pointer = json.loads(bucket.objects[POINTER])
    del pointer["sha256"]
    bucket.objects[POINTER] = json.dumps(pointer).encode()

    assert mark_good(bucket)["version"] == V1


@pytest.mark.parametrize("promote", [False, True])
def test_a_restore_during_an_upload_keeps_its_pointer(tmp_path, promote):
    target = _staging(tmp_path / "target", V1)
    before = target.objects[POINTER]
    target.pause_on = "corpus.tar.gz"

    with pytest.raises(PublishingPausedError):
        if promote:
            _promote(_staging(tmp_path / "source", V2), target)
        else:
            _publish(tmp_path, target, V2)

    assert target.objects[POINTER] == before
    assert f"versions/{V2}/corpus.tar.gz" in target.objects


def test_restore_serves_a_kept_version_that_lacks_a_newer_page_and_pauses(tmp_path):
    bucket = FakeBucket()
    _publish(tmp_path, bucket, V1, drop_guide=True)
    bad = _publish(tmp_path, bucket, V2)
    with pytest.raises(CorpusRefusedError):
        publish_site_corpus(
            read_corpus(tmp_path / V1),
            bucket,
            required_pages=[],
            baseline=_NO_BASELINE,
            rollback=True,
        )

    restored = restore_version(bucket, version=V1, reason="V2 breaks the site")

    pointer = json.loads(bucket.objects[POINTER])
    assert pointer == restored.pointer
    assert (pointer["version"], pointer["previous"]) == (V1, V2)
    assert pointer["previous_sha256"] == bad["sha256"]
    before = dict(bucket.objects)
    with pytest.raises(PublishingPausedError):
        _publish(tmp_path, bucket, V3)
    assert bucket.objects == before

    assert resume_publishing(bucket) is not None
    assert resume_publishing(bucket) is None
    assert _publish(tmp_path, bucket, V3)["version"] == V3


def test_restore_refuses_an_archive_that_fails_its_hash(tmp_path):
    bucket = FakeBucket()
    _publish(tmp_path, bucket, V1)
    _publish(tmp_path, bucket, V2)
    before = dict(bucket.objects)

    with pytest.raises(PublishError, match="SHA-256"):
        restore_version(bucket, version=V1, reason="r", sha256="0" * 64)
    bucket.objects[f"versions/{V1}/corpus.tar.gz"] = b"tampered"
    with pytest.raises(PublishError, match="SHA-256"):
        restore_version(bucket, version=V1, reason="r")
    # A version published before version.json existed needs the hash named.
    bucket.objects = dict(before)
    del bucket.objects[f"versions/{V1}/version.json"]
    with pytest.raises(PublishError, match="no SHA-256"):
        restore_version(bucket, version=V1, reason="r")
    assert bucket.objects == {
        name: data
        for name, data in before.items()
        if name != f"versions/{V1}/version.json"
    }


def _promote(
    staging: FakeBucket,
    production: FakeBucket,
    *,
    baseline: Baseline = _NO_BASELINE,
    **kwargs,
):
    """Mark the version staging's pointer names good there, then promote it, as the
    workflow passes it on."""
    pointer = json.loads(staging.objects[POINTER])
    mark_good(staging)
    return promote_site_corpus(
        staging,
        production,
        version=pointer["version"],
        sha256=pointer["sha256"],
        baseline=baseline,
        **kwargs,
    )


def test_cli_restores_pauses_and_resumes(tmp_path, capsys):
    (tmp_path / "baseline-urls.yaml").write_text("pages: []\nfiles: []\n")
    (tmp_path / "required-pages.yaml").write_text("pages: []\n")
    bucket = tmp_path / "bucket"
    for version in (V1, V2):
        site = _corpus(tmp_path / version, version)
        argv = ["--site-out", str(site), "--repo-root", str(tmp_path)]
        assert main([*argv, "--bucket", str(bucket)]) == 0
    assert main(["mark-good", "--bucket", str(bucket)]) == 0
    restore = ["restore", "--bucket", str(bucket), "--version", V1]
    assert main([*restore, "--reason", "V2 broke the site"]) == 0
    assert (bucket / "paused.json").is_file()

    site = _corpus(tmp_path / V3, V3)
    publish = ["--site-out", str(site), "--repo-root", str(tmp_path)]
    outputs = tmp_path / "outputs"
    capsys.readouterr()
    code = main([*publish, "--bucket", str(bucket), "--outputs", str(outputs)])
    assert code == 0
    assert "paused" in capsys.readouterr().out
    assert json.loads((bucket / POINTER).read_text())["version"] == V1
    assert outputs.read_text().startswith(f"version={V1}\n")

    assert main(["resume", "--bucket", str(bucket)]) == 0
    assert main([*publish, "--bucket", str(bucket)]) == 0
    assert json.loads((bucket / POINTER).read_text())["version"] == V3
    assert json.loads((bucket / "good.json").read_text())["version"] == V2


def _staging(tmp_path: Path, *versions: str) -> FakeBucket:
    bucket = FakeBucket()
    for version in versions:
        _publish(tmp_path / "staging", bucket, version)
    return bucket


def test_promote_copies_the_staging_version_unchanged(tmp_path):
    staging = _staging(tmp_path, V1, V2)
    production = FakeBucket()

    published = _promote(staging, production)

    pointer = json.loads(staging.objects[POINTER])
    assert production.writes == [
        f"versions/{V2}/files/skills/alpha.zip",
        f"versions/{V2}/version.json",
        f"versions/{V2}/corpus.tar.gz",
        POINTER,
    ]
    for name in production.writes[:3]:
        assert production.objects[name] == staging.objects[name]
    unchanged = {
        "contract_version",
        "version",
        "archive",
        "sha256",
        "content_sha256",
        "files",
    }
    assert {key: published.pointer[key] for key in unchanged} == {
        key: pointer[key] for key in unchanged
    }
    assert published.pointer["previous"] is None

    production.writes.clear()
    rerun = _promote(staging, production)
    assert rerun.unchanged
    assert production.writes == []


def test_promote_copies_the_approved_version_whatever_staging_serves(tmp_path):
    staging = _staging(tmp_path, V1)
    approved = json.loads(staging.objects[POINTER])
    mark_good(staging)
    _publish(tmp_path / "staging", staging, V2)
    production = FakeBucket()

    with pytest.raises(PublishError, match="SHA-256"):
        promote_site_corpus(
            staging,
            production,
            version=V1,
            sha256="0" * 64,
            baseline=_NO_BASELINE,
            allow_unmarked=True,
        )
    assert production.objects == {}

    published = promote_site_corpus(
        staging,
        production,
        version=approved["version"],
        sha256=approved["sha256"],
        baseline=_NO_BASELINE,
    )
    assert (published.pointer["version"], published.pointer["sha256"]) == (
        V1,
        approved["sha256"],
    )


def test_promote_refuses_a_version_staging_has_not_marked_good(tmp_path):
    staging = _staging(tmp_path, V1, V2)
    live = json.loads(staging.objects[POINTER])
    production = FakeBucket()

    def promote(**kwargs):
        return promote_site_corpus(
            staging,
            production,
            version=V2,
            sha256=live["sha256"],
            baseline=_NO_BASELINE,
            **kwargs,
        )

    with pytest.raises(PublishError, match=r"good\.json"):
        promote()
    mark_good(staging, version=V1)
    with pytest.raises(PublishError, match=r"good\.json"):
        promote()
    assert production.objects == {}
    assert promote(allow_unmarked=True).pointer["version"] == V2


def test_promote_respects_a_pause_in_production_unless_told_to_ignore_it(tmp_path):
    staging = _staging(tmp_path, V1, V2)
    production = _staging(tmp_path / "prod", V1)
    restore_version(production, version=V1, reason="hold")
    before = dict(production.objects)

    with pytest.raises(PublishingPausedError):
        _promote(staging, production)
    assert production.objects == before
    assert _promote(staging, production, ignore_pause=True).pointer["version"] == V2


def test_promote_after_a_failed_pointer_write_writes_only_the_pointer(tmp_path):
    staging = _staging(tmp_path, V1)
    production = FakeBucket()
    production.fail_on = POINTER
    with pytest.raises(PublishError):
        _promote(staging, production)

    production.fail_on = None
    production.writes.clear()
    assert _promote(staging, production).pointer["version"] == V1
    assert production.writes == [POINTER]


def test_promote_refuses_another_build_under_the_same_version_id(tmp_path):
    production = _staging(tmp_path / "prod", V1)
    staging = FakeBucket()
    _publish(
        tmp_path / "other",
        staging,
        V1,
        extra={"guide/one.md": _PAGE + "More.\n"},
    )
    before = dict(production.objects)
    with pytest.raises(PublishError, match="another archive"):
        _promote(staging, production)
    assert production.objects == before


def test_promote_refuses_an_empty_or_incomplete_staging_bucket(tmp_path):
    staging = _staging(tmp_path, V1)
    pointer = json.loads(staging.objects[POINTER])
    del staging.objects[f"versions/{V1}/corpus.tar.gz"]
    production = FakeBucket()
    for source in (FakeBucket(), staging):
        with pytest.raises(PublishError, match="incomplete"):
            promote_site_corpus(
                source,
                production,
                version=V1,
                sha256=pointer["sha256"],
                baseline=_NO_BASELINE,
                allow_unmarked=True,
            )
    assert production.objects == {}


def test_promote_refuses_an_older_version_and_a_dropped_live_page(tmp_path):
    production = _staging(tmp_path / "prod", V1, V2)
    with pytest.raises(PublishError, match="older"):
        _promote(_staging(tmp_path / "a", V1), production)
    # V1 is kept in production with the same archive, so the rollback moves only
    # the pointer.
    production.writes.clear()
    live = json.loads(production.objects[POINTER])
    rolled_back = _promote(_staging(tmp_path / "b", V1), production, rollback=True)
    assert (
        rolled_back.pointer["previous"],
        rolled_back.pointer["previous_sha256"],
    ) == (
        V2,
        live["sha256"],
    )
    assert production.writes == [POINTER]

    staging = FakeBucket()
    _publish(tmp_path / "c", staging, V3, drop_guide=True)
    with pytest.raises(CorpusRefusedError):
        _promote(staging, production)
    assert json.loads(production.objects[POINTER])["version"] == V1


def test_cli_promotes_between_local_directories(tmp_path):
    staging_dir, production_dir = tmp_path / "staging", tmp_path / "production"
    buckets = ["--from", str(staging_dir), "--bucket", str(production_dir)]
    assert main(["promote", *buckets, "--version", V1, "--sha256", "0" * 64]) == 1
    (tmp_path / "baseline-urls.yaml").write_text("pages: []\nfiles: []\n")
    (tmp_path / "required-pages.yaml").write_text("pages: []\n")
    site = _corpus(tmp_path / "site", V1)
    publish = ["--site-out", str(site), "--repo-root", str(tmp_path)]
    publish += ["--bucket", str(staging_dir)]

    def staged() -> dict[str, str]:
        outputs = tmp_path / "outputs"
        outputs.unlink(missing_ok=True)
        assert main([*publish, "--outputs", str(outputs)]) == 0
        return dict(line.split("=", 1) for line in outputs.read_text().splitlines())

    assert staged()["good_version"] == ""
    outputs = tmp_path / "mark-good-outputs"
    mark = ["mark-good", "--bucket", str(staging_dir), "--outputs", str(outputs)]
    assert main(mark) == 0
    marked = dict(line.split("=", 1) for line in outputs.read_text().splitlines())
    assert marked["good_version"] == marked["version"] == V1
    promote = ["promote", *buckets, "--repo-root", str(tmp_path)]

    code = main(
        [
            *promote,
            "--version",
            marked["good_version"],
            "--sha256",
            marked["good_sha256"],
        ]
    )

    assert code == 0
    pointer = json.loads(LocalBucket(production_dir).read(POINTER) or b"")
    assert (pointer["version"], pointer["sha256"]) == (V1, marked["sha256"])
    assert (production_dir / pointer["files"] / "skills/alpha.zip").is_file()


def test_cli_paused_publish_fails_when_there_is_no_version_to_record(tmp_path):
    (tmp_path / "baseline-urls.yaml").write_text("pages: []\nfiles: []\n")
    (tmp_path / "required-pages.yaml").write_text("pages: []\n")
    bucket = tmp_path / "bucket"
    bucket.mkdir()
    (bucket / "paused.json").write_text('{"version": "x", "reason": "r"}')
    site = _corpus(tmp_path / "site", V1)
    argv = ["--site-out", str(site), "--repo-root", str(tmp_path)]
    argv += ["--bucket", str(bucket)]

    assert main(argv) == 0
    assert main([*argv, "--outputs", str(tmp_path / "outputs")]) == 1


class _FakeSession:
    """Answers each request with the next status in `statuses`."""

    def __init__(self, statuses: list[int | type[Exception]]) -> None:
        self.statuses = statuses
        self.calls = 0

    def request(self, method: str, url: str, **kwargs) -> requests.Response:
        status = self.statuses[self.calls]
        self.calls += 1
        if not isinstance(status, int):
            raise status("connection reset")
        response = requests.Response()
        response.status_code = status
        response._content = b"{}"
        response.url = url
        response.request = requests.Request(method, url).prepare()
        return response


@pytest.mark.parametrize(
    ("statuses", "outcome", "sleeps"),
    [
        ([503, 429, requests.ConnectionError, 200], "ok", [1, 2, 4]),
        ([500, 500, 500, 500, 500], "error", [1, 2, 4, 8]),
        ([403], "error", []),
    ],
)
def test_gcs_bucket_retries_throttling_and_server_errors(statuses, outcome, sleeps):
    slept: list[float] = []
    session = _FakeSession(statuses)
    bucket = GcsBucket("b", session, sleep=slept.append)

    if outcome == "ok":
        bucket.write("x", b"data", content_type="text/plain")
    else:
        with pytest.raises(PublishError):
            bucket.write("x", b"data", content_type="text/plain")
    assert slept == sleeps
    assert session.calls == len(statuses)


def test_gcs_bucket_delete_ignores_a_missing_object():
    GcsBucket("b", _FakeSession([404]), sleep=lambda _: None).delete("gone")
