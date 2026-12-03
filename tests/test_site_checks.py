"""Tests for `site_checks.check_site_files` on small hand-written corpora, one per rule
the checks add to the site corpus build."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dfo_docs.site_checks import (
    BASELINE_FILE,
    Baseline,
    Redirect,
    SiteChecksError,
    check_site_files,
    load_baseline,
    load_required_pages,
)

_REPO = Path(__file__).resolve().parent.parent
_NO_BASELINE = Baseline(pages=(), files=())

_PAGE = '---\nid: "x"\ntitle: "X"\n---\n\n'


def _corpus(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    return root


def _meta(*pages: str) -> str:
    return json.dumps({"pages": list(pages)})


def _valid(root: Path) -> Path:
    """A corpus that breaks no rule: a nav group, skill spreads, a folder page, a page
    whose name ends in `index`, and a folder spread before it is listed by name."""
    return _corpus(
        root,
        {
            "index.md": _PAGE,
            "meta.json": _meta("index", "...shared", "guide", "skills", "(group)"),
            "guide/index.md": _PAGE,
            "guide/meta.json": _meta("one", "search-index", "../shared"),
            "guide/one.md": _PAGE,
            "guide/search-index.md": _PAGE,
            "shared/index.md": _PAGE,
            "shared/meta.json": _meta("page"),
            "shared/page.md": _PAGE,
            "(group)/meta.json": _meta("../extra"),
            "extra.md": _PAGE,
            "skills/meta.json": _meta("alpha"),
            "skills/alpha/index.md": _PAGE,
            "skills/alpha/meta.json": _meta("...references"),
            "skills/alpha/references/meta.json": _meta("flow"),
            "skills/alpha/references/flow.md": _PAGE,
        },
    )


def _messages(root: Path, **kwargs) -> list[str]:
    findings = check_site_files(
        root,
        required_pages=kwargs.get("required_pages", ()),
        redirects=(),
        baseline=_NO_BASELINE,
    )
    return [finding.message for finding in findings]


def test_a_valid_corpus_passes(tmp_path):
    root = _valid(tmp_path)
    assert (
        check_site_files(
            root,
            required_pages=[
                "",
                "guide/one",
                "guide/search-index",
                "skills/alpha/references/flow",
            ],
            redirects=[Redirect("old", "guide/one")],
            baseline=Baseline(pages=("old", "extra"), files=()),
        )
        == []
    )


def test_raw_html_outside_code_is_an_error(tmp_path):
    root = _valid(tmp_path)
    (root / "extra.md").write_text(
        _PAGE
        + "Fine.\nPress <kbd>Ctrl</kbd>.\n\n<div>block</div>\n\n"
        + "```html\n<b>code</b>\n```\n"
    )
    findings = check_site_files(
        root, required_pages=(), redirects=(), baseline=_NO_BASELINE
    )
    assert [(f.path, f.line) for f in findings] == [("extra.md", 7), ("extra.md", 9)]


def test_a_page_no_meta_lists_is_an_error(tmp_path):
    root = _valid(tmp_path)
    (root / "guide/two.md").write_text(_PAGE)
    (root / "(orphan)").mkdir()
    (root / "(orphan)/meta.json").write_text(_meta("../lost"))
    (root / "lost.md").write_text(_PAGE)
    findings = check_site_files(
        root, required_pages=(), redirects=(), baseline=_NO_BASELINE
    )
    assert [f.path for f in findings] == ["guide/two.md", "lost.md"]


def test_a_missing_required_page_is_an_error(tmp_path):
    root = _valid(tmp_path)
    findings = check_site_files(
        root,
        required_pages=["guide/one", "build"],
        redirects=(),
        baseline=_NO_BASELINE,
    )
    assert [f.path for f in findings] == ["build"]


def test_redirects_need_a_page_target_and_a_pageless_source(tmp_path):
    root = _valid(tmp_path)
    findings = check_site_files(
        root,
        required_pages=(),
        redirects=[
            Redirect("old", "guide/gone"),
            Redirect("guide/one", "extra"),
            Redirect("fine", "extra"),
        ],
        baseline=_NO_BASELINE,
    )
    assert [f.path for f in findings] == ["guide/gone", "guide/one"]


def test_required_pages_file_rejects_a_row_without_a_path(tmp_path):
    file = tmp_path / "required-pages.yaml"
    file.write_text("pages:\n  - used_by: header\n")
    with pytest.raises(SiteChecksError):
        load_required_pages(file)


def test_the_baseline_file_holds_the_urls_production_served():
    baseline = load_baseline(_REPO / BASELINE_FILE)
    assert (len(set(baseline.pages)), len(set(baseline.files))) == (108, 14)
    assert "" in baseline.pages
    assert all(name.endswith(".zip") for name in baseline.files)
