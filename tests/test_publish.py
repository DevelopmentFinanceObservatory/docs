"""Tests for `publish`: the upload order, the refusals, and pruning, against an
in-memory bucket and a local directory standing in for one."""

from __future__ import annotations

import hashlib
import io
import json
import tarfile
from pathlib import Path

import pytest

from dfo_docs.publish import (
    POINTER,
    CorpusRefusedError,
    LocalBucket,
    PublishError,
    main,
    publish_site_corpus,
    read_corpus,
    versions_to_prune,
)

_PAGE = '---\nid: "x"\ntitle: "X"\n---\n\nText.\n'
V1 = "20261201T060000Z-1111111"
V2 = "20261202T060000Z-2222222"
V3 = "20261203T060000Z-3333333"
V4 = "20261204T060000Z-4444444"


class FakeBucket:
    """A dict of objects that records each write and can fail one object name."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.writes: list[str] = []
        self.fail_on: str | None = None

    def read(self, name: str) -> bytes | None:
        return self.objects.get(name)

    def write(self, name: str, data: bytes, *, content_type: str) -> None:
        assert content_type
        if self.fail_on is not None and name.endswith(self.fail_on):
            raise PublishError(f"upload of {name} failed")
        self.writes.append(name)
        self.objects[name] = data

    def names(self, prefix: str) -> list[str]:
        return sorted(name for name in self.objects if name.startswith(prefix))

    def delete(self, name: str) -> None:
        del self.objects[name]

    def versions(self) -> set[str]:
        return {name.split("/")[1] for name in self.names("versions/")}


def _corpus(
    root: Path,
    version: str,
    *,
    drop_guide: bool = False,
    redirects: tuple[tuple[str, str], ...] = (),
    extra: dict[str, str] | None = None,
) -> Path:
    files = {
        "index.md": _PAGE,
        "meta.json": json.dumps({"pages": ["index", "guide", "skills"]}),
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
    (root / "skills/alpha.zip").write_bytes(b"PK zip bytes")
    return root


def _publish(tmp_path: Path, bucket: FakeBucket, version: str, **kwargs) -> dict:
    root = _corpus(tmp_path / version, version, **kwargs)
    return publish_site_corpus(read_corpus(root), bucket, required_pages=[""]).pointer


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


@pytest.mark.parametrize("failing", ["alpha.zip", "corpus.tar.gz", POINTER])
def test_a_failed_upload_leaves_the_pointer_unchanged(tmp_path, failing):
    bucket = FakeBucket()
    _publish(tmp_path, bucket, V1)
    before = bucket.objects[POINTER]

    bucket.fail_on = failing
    with pytest.raises(PublishError):
        _publish(tmp_path, bucket, V2)

    assert bucket.objects[POINTER] == before
    assert V1 in bucket.versions()


def test_names_the_replaced_version_as_previous(tmp_path):
    bucket = FakeBucket()
    _publish(tmp_path, bucket, V1)
    assert _publish(tmp_path, bucket, V2)["previous"] == V1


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


def test_refuses_a_live_page_that_disappears_without_a_redirect(tmp_path):
    bucket = FakeBucket()
    _publish(tmp_path, bucket, V1)
    before = dict(bucket.objects)

    with pytest.raises(CorpusRefusedError) as refused:
        _publish(tmp_path, bucket, V2, drop_guide=True)

    assert [finding.path for finding in refused.value.findings] == ["guide/one"]
    assert bucket.objects == before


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
        publish_site_corpus(corpus, bucket, required_pages=[])
    assert json.loads(bucket.objects[POINTER])["version"] == V1

    published = publish_site_corpus(corpus, bucket, required_pages=[], check_live=False)
    assert published.pointer["previous"] == V1


def test_refuses_a_version_already_in_the_bucket(tmp_path):
    bucket = FakeBucket()
    _publish(tmp_path, bucket, V1)
    with pytest.raises(PublishError):
        publish_site_corpus(
            read_corpus(tmp_path / V1), bucket, required_pages=[], check_live=False
        )


def test_refuses_a_file_the_contract_does_not_serve(tmp_path):
    root = _corpus(tmp_path / V1, V1, extra={"skills/page.html": "<p>x</p>"})
    with pytest.raises(PublishError):
        read_corpus(root)


def test_cli_publishes_to_a_local_directory(tmp_path):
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
