"""Tests for `publish`: the upload order, the refusals, and pruning, against an
in-memory bucket and a local directory standing in for one."""

from __future__ import annotations

import hashlib
import io
import json
import tarfile
from pathlib import Path

import pytest
import requests

from dfo_docs.publish import (
    POINTER,
    CorpusRefusedError,
    GcsBucket,
    LocalBucket,
    PublishError,
    main,
    promote_site_corpus,
    publish_site_corpus,
    read_corpus,
    versions_to_prune,
)
from dfo_docs.site_checks import Baseline

_PAGE = '---\nid: "x"\ntitle: "X"\n---\n\nText.\n'
_HOME = (
    '---\nid: "x"\ntitle: "X"\ntemplate: "home"\nhome: {"heading": "H", '
    '"jobs": [{"name": "N", "title": "T", "lede": "L", "pages": ["guide"]}], '
    '"connect": {"title": "T", "text": "X", "pages": []}}\n---\n\nText.\n'
)
V1 = "20261201T060000Z-1111111"
V2 = "20261202T060000Z-2222222"
V3 = "20261203T060000Z-3333333"
V4 = "20261204T060000Z-4444444"
V0 = "20261130T060000Z-0000000"
_NO_BASELINE = Baseline(pages=(), files=())


class FakeBucket:
    """A dict of objects that records each write and can fail one object name."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.writes: list[str] = []
        self.fail_on: str | None = None
        self.fail_delete: str | None = None
        self.fail_list: str | None = None

    def read(self, name: str) -> bytes | None:
        return self.objects.get(name)

    def write(self, name: str, data: bytes, *, content_type: str) -> None:
        assert content_type
        if self.fail_on is not None and name.endswith(self.fail_on):
            raise PublishError(f"upload of {name} failed")
        self.writes.append(name)
        self.objects[name] = data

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
) -> Path:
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
        "skills/alpha.md": _PAGE,
        "corpus.json": json.dumps(
            {
                "contract_version": 1,
                "version": version,
                "redirects": [{"from": s, "to": t} for s, t in redirects],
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
    pointer = _publish(tmp_path, bucket, V1)

    assert bucket.writes == [
        f"versions/{V1}/files/skills/alpha.zip",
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
            "skills/alpha.md",
            "skills/meta.json",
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
    for version in (V1, V2, V3):
        _publish(tmp_path, bucket, version)

    bucket.fail_delete = "alpha.zip"
    published = publish_site_corpus(
        read_corpus(_corpus(tmp_path / V4, V4)),
        bucket,
        required_pages=[],
        baseline=_NO_BASELINE,
    )
    assert json.loads(bucket.objects[POINTER])["version"] == V4
    assert published.pruned == ()
    assert len(published.warnings) == 1
    # The archive goes last, so the version stays complete for the next prune.
    assert f"versions/{V1}/corpus.tar.gz" in bucket.objects

    bucket.fail_delete = None
    bucket.fail_list = "versions/"
    corpus = read_corpus(_corpus(tmp_path / "v5", "20261205T060000Z-5555555"))
    published = publish_site_corpus(
        corpus, bucket, required_pages=[], baseline=_NO_BASELINE
    )
    assert published.pointer["version"] == "20261205T060000Z-5555555"
    assert len(published.warnings) == 1


def test_prunes_only_complete_versions(tmp_path):
    bucket = FakeBucket()
    bucket.objects[f"versions/{V0}/files/skills/alpha.zip"] = b"partial"
    for version in (V1, V2, V3, V4):
        _publish(tmp_path, bucket, version)
    assert bucket.versions() == {V0, V2, V3, V4}


def test_names_the_replaced_version_and_its_hash_as_previous(tmp_path):
    bucket = FakeBucket()
    first = _publish(tmp_path, bucket, V1)
    assert first["previous_sha256"] is None
    second = _publish(tmp_path, bucket, V2)
    assert (second["previous"], second["previous_sha256"]) == (V1, first["sha256"])


def test_keeps_the_live_version_and_the_previous_two(tmp_path):
    bucket = FakeBucket()
    for version in (V1, V2, V3, V4):
        _publish(tmp_path, bucket, version)

    assert bucket.versions() == {V2, V3, V4}
    assert not bucket.names(f"versions/{V1}/")


@pytest.mark.parametrize(
    ("versions", "live", "previous", "keep", "pruned"),
    [
        ([V1, V2, V3, V4], V4, V3, 2, [V1]),
        ([V1, V2, V3, V4], V4, V3, 1, [V1, V2]),
        # After a rollback the live version is older than the one it replaced, and
        # both stay whatever their age.
        ([V1, V2, V3, V4], V1, V4, 1, [V2, V3]),
        ([V1], V1, None, 2, []),
    ],
)
def test_versions_to_prune(versions, live, previous, keep, pruned):
    assert (
        versions_to_prune(versions, live=live, previous=previous, keep=keep) == pruned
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
            return promote_site_corpus(staging, target, baseline=_BASELINE)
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


def test_refuses_a_file_the_contract_does_not_serve(tmp_path):
    root = _corpus(tmp_path / V1, V1, extra={"skills/page.html": "<p>x</p>"})
    with pytest.raises(PublishError):
        read_corpus(root)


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


def _staging(tmp_path: Path, *versions: str) -> FakeBucket:
    bucket = FakeBucket()
    for version in versions:
        _publish(tmp_path / "staging", bucket, version)
    return bucket


def test_promote_copies_the_staging_version_unchanged(tmp_path):
    staging = _staging(tmp_path, V1, V2)
    production = FakeBucket()

    published = promote_site_corpus(staging, production, baseline=_NO_BASELINE)

    pointer = json.loads(staging.objects[POINTER])
    assert production.writes == [
        f"versions/{V2}/files/skills/alpha.zip",
        f"versions/{V2}/corpus.tar.gz",
        POINTER,
    ]
    for name in production.writes[:2]:
        assert production.objects[name] == staging.objects[name]
    unchanged = {"contract_version", "version", "archive", "sha256", "files"}
    assert {key: published.pointer[key] for key in unchanged} == {
        key: pointer[key] for key in unchanged
    }
    assert published.pointer["previous"] is None

    production.writes.clear()
    rerun = promote_site_corpus(staging, production, baseline=_NO_BASELINE)
    assert rerun.unchanged
    assert production.writes == []


def test_promote_after_a_failed_pointer_write_writes_only_the_pointer(tmp_path):
    staging = _staging(tmp_path, V1)
    production = FakeBucket()
    production.fail_on = POINTER
    with pytest.raises(PublishError):
        promote_site_corpus(staging, production, baseline=_NO_BASELINE)

    production.fail_on = None
    production.writes.clear()
    assert (
        promote_site_corpus(staging, production, baseline=_NO_BASELINE).pointer[
            "version"
        ]
        == V1
    )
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
        promote_site_corpus(staging, production, baseline=_NO_BASELINE)
    assert production.objects == before


def test_promote_refuses_an_empty_or_incomplete_staging_bucket(tmp_path):
    with pytest.raises(PublishError, match="no current"):
        promote_site_corpus(FakeBucket(), FakeBucket(), baseline=_NO_BASELINE)

    staging = _staging(tmp_path, V1)
    del staging.objects[f"versions/{V1}/corpus.tar.gz"]
    production = FakeBucket()
    with pytest.raises(PublishError, match="incomplete"):
        promote_site_corpus(staging, production, baseline=_NO_BASELINE)
    assert production.objects == {}


def test_promote_refuses_an_older_version_and_a_dropped_live_page(tmp_path):
    production = _staging(tmp_path / "prod", V1, V2)
    with pytest.raises(PublishError, match="older"):
        promote_site_corpus(
            _staging(tmp_path / "a", V1), production, baseline=_NO_BASELINE
        )
    # V1 is kept in production with the same archive, so the rollback moves only
    # the pointer.
    production.writes.clear()
    live = json.loads(production.objects[POINTER])
    rolled_back = promote_site_corpus(
        _staging(tmp_path / "b", V1), production, baseline=_NO_BASELINE, rollback=True
    )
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
        promote_site_corpus(staging, production, baseline=_NO_BASELINE)
    assert json.loads(production.objects[POINTER])["version"] == V1


def test_cli_promotes_between_local_directories(tmp_path):
    staging_dir, production_dir = tmp_path / "staging", tmp_path / "production"
    assert (
        main(["promote", "--from", str(staging_dir), "--bucket", str(production_dir)])
        == 1
    )
    (tmp_path / "baseline-urls.yaml").write_text("pages: []\nfiles: []\n")
    (tmp_path / "required-pages.yaml").write_text("pages: []\n")
    site = _corpus(tmp_path / "site", V1)
    argv = ["--site-out", str(site), "--repo-root", str(tmp_path)]
    assert main([*argv, "--bucket", str(staging_dir)]) == 0

    code = main(
        [
            "promote",
            "--from",
            f"file://{staging_dir}",
            "--bucket",
            str(production_dir),
            "--repo-root",
            str(tmp_path),
        ]
    )

    assert code == 0
    pointer = json.loads(LocalBucket(production_dir).read(POINTER) or b"")
    assert pointer["version"] == V1
    assert (production_dir / pointer["files"] / "skills/alpha.zip").is_file()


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
