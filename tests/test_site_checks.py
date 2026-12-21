"""Tests for `site_checks.check_site_files` on small hand-written corpora, one per rule
the checks add to the site corpus build."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dfo_docs.guards import Severity
from dfo_docs.site_checks import (
    BASELINE_FILE,
    Baseline,
    Redirect,
    SiteChecksError,
    check_site_files,
    load_baseline,
    load_required_pages,
    load_tabs,
)

_REPO = Path(__file__).resolve().parent.parent
_NO_BASELINE = Baseline(pages=(), files=())

_PAGE = '---\nid: "x"\ntitle: "X"\n---\n\n'

_HOME_BLOCK = {
    "heading": "What do you want to do?",
    "jobs": [
        {"name": "A", "title": "Do A", "lede": "Read these.", "pages": ["guide/one"]},
        {"name": "B", "title": "Do B", "lede": "Then these.", "pages": ["extra"]},
    ],
    "connect": {"title": "Connect", "text": "One address.", "pages": []},
}


def _home(block: object = _HOME_BLOCK, *, extra: str = "") -> str:
    """The front matter of a hub home with `block` as its `home` block, as the build
    writes it."""
    return (
        f'---\nid: "x"\ntitle: "X"\ntemplate: "home"\nhome: {json.dumps(block)}\n'
        f"{extra}---\n\n"
    )


def _corpus(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    return root


def _meta(*pages: str) -> str:
    return json.dumps({"pages": list(pages)})


def _root_meta(tabs: object) -> str:
    return json.dumps(
        {"pages": ["index", "...shared", "guide", "skills", "(group)"], "tabs": tabs}
    )


_TABS = [
    {"title": "A", "icon": "note", "paths": ["guide", "extra"]},
    {"title": "B", "icon": "book", "paths": ["shared", "skills/alpha"]},
    {"title": "Empty", "icon": "edit", "paths": []},
]


def _valid(root: Path) -> Path:
    """A corpus that breaks no rule: a nav group, skill spreads, a folder page, a page
    whose name ends in `index`, and a folder spread before it is listed by name."""
    return _corpus(
        root,
        {
            "index.md": _home(),
            "meta.json": _root_meta(_TABS),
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


def _tab_errors(root: Path, tabs: object) -> list[str | None]:
    (root / "meta.json").write_text(_root_meta(tabs))
    return [
        finding.path
        for finding in check_site_files(
            root, required_pages=(), redirects=(), baseline=_NO_BASELINE
        )
    ]


@pytest.mark.parametrize(
    ("tabs", "paths"),
    [
        # `shared` matches `shared/page` but `share` and `guide-v2` match nothing.
        (
            [
                {"title": "A", "icon": "i", "paths": ["guide", "extra", "shared"]},
                {"title": "B", "icon": "i", "paths": ["skills", "guide-v2"]},
            ],
            ["guide-v2"],
        ),
        # the same path in two tabs
        (
            [
                {"title": "A", "icon": "i", "paths": ["guide", "extra", "shared"]},
                {"title": "B", "icon": "i", "paths": ["skills", "shared"]},
            ],
            ["shared"],
        ),
        # a page no tab holds: `extra` and everything under `skills`
        (
            [{"title": "A", "icon": "i", "paths": ["guide", "shared"]}],
            ["extra", "skills/alpha", "skills/alpha/references/flow"],
        ),
        # a list that is absent or malformed
        (None, ["meta.json"]),
        ([{"title": "A", "paths": ["guide"]}], ["meta.json"]),
        ([{"title": "", "icon": "i", "paths": ["guide"]}], ["meta.json"]),
        ([{"title": "A", "icon": "i", "paths": [""]}], ["meta.json"]),
        ([{"title": "A", "icon": "i", "paths": ["guide/"]}], ["meta.json"]),
    ],
    ids=[
        "names-nothing",
        "two-tabs",
        "unplaced-page",
        "no-list",
        "no-icon",
        "empty-title",
        "empty-path",
        "trailing-slash",
    ],
)
def test_tabs_must_place_every_page_once_on_real_paths(tmp_path, tabs, paths):
    assert _tab_errors(_valid(tmp_path), tabs) == paths


def test_a_longer_path_takes_the_page_from_its_folder(tmp_path):
    tabs = [
        {"title": "A", "icon": "i", "paths": ["guide", "shared", "skills"]},
        {"title": "B", "icon": "i", "paths": ["extra", "guide/one"]},
    ]
    assert _tab_errors(_valid(tmp_path), tabs) == []


def test_raw_html_outside_code_is_an_error(tmp_path):
    root = _valid(tmp_path)
    (root / "extra.md").write_text(
        _PAGE
        + "Fine.\nPress <kbd>Ctrl</kbd>.\n\n<div>block</div>\n\n"
        + "```html\n<b>code</b>\n```\n\n"
        + "A [note][^a].\n\n[^a]: One.\n\n    Two <b>x</b>.\n"
    )
    findings = check_site_files(
        root, required_pages=(), redirects=(), baseline=_NO_BASELINE
    )
    assert [(f.path, f.line) for f in findings] == [
        ("extra.md", 7),
        ("extra.md", 9),
        ("extra.md", 19),
    ]


def test_a_page_no_meta_lists_is_an_error(tmp_path):
    root = _valid(tmp_path)
    (root / "guide/two.md").write_text(_PAGE)
    (root / "(orphan)").mkdir()
    (root / "(orphan)/meta.json").write_text(_meta("../lost"))
    (root / "lost.md").write_text(_PAGE)
    tabs = [*_TABS, {"title": "C", "icon": "i", "paths": ["lost"]}]
    (root / "meta.json").write_text(_root_meta(tabs))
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


def test_a_redirect_needs_a_page_target_and_waits_while_its_source_is_a_page(
    tmp_path,
):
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
    assert [(f.path, f.severity) for f in findings] == [
        ("guide/gone", Severity.ERROR),
        ("guide/one", Severity.WARNING),
    ]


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


def test_the_hub_lists_five_tabs_and_a_row_needs_its_keys(tmp_path):
    assert [tab.title for tab in load_tabs(_REPO / "hub.yaml")] == [
        "Get started",
        "Data",
        "Build",
        "Reference",
        "Technical blog",
    ]
    file = tmp_path / "hub.yaml"
    file.write_text("tabs:\n  - title: A\n    paths: [x]\n")
    with pytest.raises(SiteChecksError):
        load_tabs(file)


_ESSAY = '---\nid: "x"\ntitle: "X"\ntemplate: "essay"\ndate: "2026-12-03"\n'


@pytest.mark.parametrize(
    ("front", "fragments"),
    [
        (_ESSAY + 'author: "A"\ntags: ["a", "b"]\nstatus: "draft"\n', ()),
        ('---\nid: "x"\ntitle: "X"\ntemplate: "essay-index"\n', ("",)),
        ('---\nid: "x"\ntitle: "X"\ntemplate: "essay"\n', ("",)),
        (_ESSAY.replace("2026-12-03", "2026-02-30"), ("",)),
        (_ESSAY.replace("2026-12-03", "3 Dec 2026"), ("",)),
        (_ESSAY.replace("2026-12-03", "2026-W49-4"), ("",)),
        (_ESSAY + 'tags: ["a", "a"]\n', ("",)),
        (_ESSAY + 'author: ""\n', ("",)),
        (_ESSAY + 'tags: "a"\n', ("",)),
        (_ESSAY + 'status: "final"\n', ("",)),
        ('---\nid: "x"\ntitle: "X"\ntemplate: "blog"\n', ("",)),
        ('---\nid: "x"\ntitle: "X"\ndate: "2026-12-03"\n', ("",)),
        ('---\nid: "x"\ntitle: "X"\ntemplate: "changelog"\n', ("",)),
        ('---\nid: "x"\ntitle: "X"\ntemplate: "changelog-entry"\n', ("",)),
        ('---\nid: "x"\ntitle: "X"\nkeywords: ["a", "b c"]\n', ()),
        (_ESSAY + 'keywords: ["a"]\n', ()),
        ('---\nid: "x"\ntitle: "X"\nkeywords: "a"\n', ("keywords",)),
        ('---\nid: "x"\ntitle: "X"\nkeywords: ["a", " "]\n', ("keywords",)),
        ('---\nid: "x"\ntitle: "X"\nkeywords: ["a", "a"]\n', ("keywords",)),
    ],
    ids=[
        "full-essay",
        "index-outside-tech-blog",
        "no-date",
        "no-such-day",
        "prose-date",
        "week-date",
        "repeated-tag",
        "empty-author",
        "tags-not-a-list",
        "other-status",
        "other-template",
        "date-without-template",
        "changelog-template",
        "changelog-entry-template",
        "keywords-on-a-page",
        "keywords-on-an-essay",
        "keywords-not-a-list",
        "blank-keyword",
        "repeated-keyword",
    ],
)
def test_template_front_matter_follows_the_contract(tmp_path, front, fragments):
    root = _valid(tmp_path)
    (root / "extra.md").write_text(front + "---\n\nBody.\n")
    findings = check_site_files(
        root, required_pages=(), redirects=(), baseline=_NO_BASELINE
    )
    assert [f.path for f in findings] == ["extra.md"] * len(fragments)
    for finding, fragment in zip(findings, fragments, strict=True):
        assert fragment in finding.message


_PATTERN = '---\nid: "x"\ntitle: "X"\ntemplate: "pattern"\n'
_TAB_INDEX = '---\nid: "x"\ntitle: "X"\ntemplate: "tab-index"\n'


@pytest.mark.parametrize(
    ("file", "front", "fragments"),
    [
        ("extra.md", _PATTERN + 'status: "draft"\nblocks: ["guide/one", ""]\n', ("",)),
        ("extra.md", _PATTERN + 'status: "draft"\nblocks: ["guide/one"]\n', ()),
        ("extra.md", _PATTERN + 'blocks: ["guide/gone"]\n', ("guide/gone",)),
        ("extra.md", _PATTERN + 'blocks: ["guide/one", "guide/one"]\n', ("repeat",)),
        ("extra.md", _PATTERN + 'blocks: "guide/one"\n', ("",)),
        ("extra.md", _PATTERN + 'status: "final"\n', ("",)),
        ("extra.md", _PATTERN + 'date: "2026-12-03"\n', ("date",)),
        (
            "extra.md",
            '---\nid: "x"\ntitle: "X"\nblocks: ["guide/one"]\n',
            ("template: pattern",),
        ),
        (
            "extra.md",
            '---\nid: "x"\ntitle: "X"\nstatus: "draft"\n',
            ("template: essay or pattern",),
        ),
        (
            "extra.md",
            _ESSAY + 'blocks: ["guide/one"]\n',
            ("template: pattern",),
        ),
        ("extra.md", '---\nid: "x"\ntitle: "X"\ntemplate: "pattern-index"\n', ("",)),
        (
            "build/patterns/index.md",
            '---\nid: "x"\ntitle: "X"\ntemplate: "pattern-index"\n',
            (),
        ),
        (
            "build/patterns/index.md",
            '---\nid: "x"\ntitle: "X"\ntemplate: "pattern-index"\nstatus: "draft"\n',
            ("status",),
        ),
        ("guide/index.md", _TAB_INDEX, ()),
        ("guide/index.md", _TAB_INDEX + 'status: "draft"\n', ("status",)),
        ("shared/index.md", _TAB_INDEX, ()),
        ("shared/page.md", _TAB_INDEX, ("first path",)),
        ("skills/alpha/index.md", _TAB_INDEX, ("first path",)),
        ("extra.md", _home()[: -len("---\n\n")], ("index.md alone",)),
        (
            "extra.md",
            f'---\nid: "x"\ntitle: "X"\nhome: {json.dumps(_HOME_BLOCK)}\n',
            ("template: home",),
        ),
    ],
    ids=[
        "empty-block-path",
        "full-pattern",
        "unresolved-block",
        "repeated-block",
        "blocks-not-a-list",
        "other-status",
        "essay-key-on-pattern",
        "blocks-without-template",
        "status-without-template",
        "essay-with-blocks",
        "index-outside-build-patterns",
        "index",
        "status-on-index",
        "tab-index-on-first-tab-landing",
        "status-on-tab-index",
        "tab-index-on-second-tab-landing",
        "tab-index-on-a-page",
        "tab-index-on-a-later-path",
        "home-outside-the-hub-root",
        "home-block-without-template",
    ],
)
def test_pattern_front_matter_follows_the_contract(tmp_path, file, front, fragments):
    # A page at build/patterns/index.md is in no meta.json and no tab; those findings
    # are the same with plain front matter, so only the difference counts.
    root = _valid(tmp_path)
    (root / file).parent.mkdir(parents=True, exist_ok=True)

    def findings(text: str) -> list[str]:
        (root / file).write_text(text + "---\n\nBody.\n")
        found = check_site_files(
            root, required_pages=(), redirects=(), baseline=_NO_BASELINE
        )
        return [f.message for f in found]

    plain = findings('---\nid: "x"\ntitle: "X"\n')
    extra = [message for message in findings(front) if message not in plain]
    assert len(extra) == len(fragments)
    for message, fragment in zip(extra, fragments, strict=True):
        assert fragment in message


def _job(**change: object) -> dict[str, object]:
    """`_HOME_BLOCK` with its first job's keys replaced by `change`; a `None` drops one."""
    job = {**_HOME_BLOCK["jobs"][0], **change}
    job = {key: value for key, value in job.items() if value is not None}
    return {**_HOME_BLOCK, "jobs": [job, *_HOME_BLOCK["jobs"][1:]]}


@pytest.mark.parametrize(
    ("front", "fragments"),
    [
        (_home(), ()),
        (_PAGE, ("needs template: home",)),
        ('---\nid: "x"\ntitle: "X"\ntemplate: "home"\n---\n\n', ("needs template",)),
        (_home(["a"]), ("home must be a mapping",)),
        (_home({**_HOME_BLOCK, "intro": "Hi"}), ("'intro'",)),
        (_home({**_HOME_BLOCK, "heading": " "}), ("home.heading",)),
        (_home({**_HOME_BLOCK, "jobs": []}), ("home.jobs",)),
        (_home({**_HOME_BLOCK, "jobs": ["guide/one"]}), ("home.jobs[0]",)),
        (_home(_job(summary="S")), ("home.jobs[0] has unknown key 'summary'",)),
        (_home(_job(lede=None)), ("home.jobs[0].lede",)),
        (_home(_job(pages=[])), ("home.jobs[0].pages",)),
        (_home(_job(pages=["guide/"])), ("home.jobs[0].pages",)),
        (_home(_job(pages=["guide/gone"])), ("'guide/gone'",)),
        (_home(_job(pages=["extra", "extra"])), ("repeat",)),
        (_home({**_HOME_BLOCK, "connect": None}), ("home.connect",)),
        (
            _home({**_HOME_BLOCK, "connect": {"title": "C", "text": "", "url": "u"}}),
            ("'url'", "home.connect.text", "home.connect.pages"),
        ),
        (
            _home(
                {**_HOME_BLOCK, "connect": {**_HOME_BLOCK["connect"], "pages": ["x"]}}
            ),
            ("home.connect.pages names 'x'",),
        ),
        (_home(extra='status: "draft"\n'), ("status needs template",)),
    ],
    ids=[
        "full-home",
        "no-template",
        "no-home-block",
        "block-not-a-mapping",
        "unknown-block-key",
        "blank-heading",
        "no-jobs",
        "job-not-a-mapping",
        "unknown-job-key",
        "job-without-lede",
        "job-without-pages",
        "page-with-a-trailing-slash",
        "unresolved-page",
        "repeated-page",
        "no-connect",
        "broken-connect",
        "unresolved-connect-page",
        "pattern-key-on-home",
    ],
)
def test_home_front_matter_follows_the_contract(tmp_path, front, fragments):
    root = _valid(tmp_path)
    (root / "index.md").write_text(front)
    findings = check_site_files(
        root, required_pages=(), redirects=(), baseline=_NO_BASELINE
    )
    assert [f.path for f in findings] == ["index.md"] * len(fragments)
    for finding, fragment in zip(findings, fragments, strict=True):
        assert fragment in finding.message
