"""Tests for the site corpus `--site-out` writes, against docs/contracts/docs-corpus.md.

One build runs per module: `cli.main` over a small registry of real local `git init`
repositories (a docs source with a nested group, a skill source with categories and
references, an external row, and a hub heading with a landing page holding an essay), as `test_cli.py` builds them. Each test reads the
output and checks one rule of the contract.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import zipfile
from pathlib import Path

import pytest
import yaml
from markdown_it import MarkdownIt

from dfo_docs.cli import main

_DATE = "2026-08-14T16:43:28+00:00"
_FRONTMATTER_RE = re.compile(r"\A---\n(?P<body>.*?)\n---\n", re.DOTALL)
_ALLOWED_KEYS = {
    "id",
    "title",
    "description",
    "kind",
    "external_url",
    "source_repo",
    "source_path",
    "source_commit",
    "last_modified",
    "template",
    "date",
    "author",
    "tags",
    "status",
    "blocks",
    "home",
    "keywords",
}


def _git(repo: Path, *args: str) -> None:
    env = {
        **os.environ,
        "GIT_AUTHOR_DATE": _DATE,
        "GIT_COMMITTER_DATE": _DATE,
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
    }
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, env=env)


def _repo(path: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        (path / name).write_text(text)
    _git(path, "init", "-q")
    _git(path, "add", "-A")
    _git(path, "commit", "-q", "-m", "init")
    _git(path, "branch", "-M", "main")
    return path


_START = """\
---
description: Start here.
keywords: [begin, onboarding]
---

# Start

Keys reset at 00:00 UTC each day.

!!! warning "Mind the gap"
    Figures before 2010 use an older sector list.

!!! danger
    Hot.

!!! danger "Live wire"
    Do not touch.

!!! example "Worked example"
    Sum the flows.

??? question "Why two lists?"
    The sector codes changed.

??? tip "Folded"
    Hidden by default.

:::tabs

::tab{label="uv"}

```bash
uv add pkg
```

::tab{label="pip"}

```bash
pip install pkg
```

:::

Run it as [usage shows](/docs/tools/pkg/usage#run), browse [/data](/data), or read
[the next page](next.md) and [the package](../../pkg/index.md). Write a link as
`[x](gone.md)` or ``[y](`gone.md`)``.

```python
# A comment, not a heading
print("[x](next.md)")
```
"""

_USAGE = """\
# Usage

1. Install it.

    === "uv"

        ```bash
        uv add pkg
        ```

    === "pip"

        Into the active environment:

        ```bash
        pip install pkg
        ```

2. Run it.
"""


_FIGURE = """\
```figure
wide: figures/fig1.svg
narrow: figures/fig1-narrow.svg
alt: A frame labelled six blocks.
stepped: true
```
"""

# A note, whose footnote is one paragraph as the site requires, and a plain footnote,
# which may hold more.
_NOTES = """\
Tools that work [across publishers][^across] are rare.[^plain]

[^across]: [SDMX](https://sdmx.org) shows it can be done.

[^plain]: A plain footnote.

    Its second paragraph.
"""

_ESSAY = f"""\
---
description: Why.
template: essay
date: 2026-12-03
tags: [data model]
status: draft
---

# First

{_FIGURE}
1. *One* **and** `one` ~~one~~.
2. Two.

{_NOTES}
"""

_SVG = '<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>\n'

_PATTERN = """\
---
template: pattern
blocks: [guide/start]
---

# Next
"""

_HOME = f"""\
---
template: home
home:
    heading: What do you want to do?
    jobs:
        - name: Learn
          title: Learn the basics
          lede: Start here.
          pages: [guide/start, guide/next]
    connect:
        title: Connect
        text: One address.
        pages: []
---

# Home

Start with [the guide](guide/start.md).

{_FIGURE.replace("wide: ", "wide: tech-blog/").replace("stepped: true", "stepped: false")}
"""

_REQUIRED_PAGES = "pages:\n  - path: ''\n  - path: guide/start\n"
_NO_REDIRECTS = "redirects: []\n"
_BASELINE = "pages:\n  - path: guide/next\nfiles:\n  - path: skills/alpha.zip\n"


def _registry(root: Path, *, override: dict[str, str] | None = None) -> Path:
    """A dfo-docs-shaped registry under `root`, with its source repositories beside it.

    `override` replaces or adds files of the registry by path."""
    pkg = _repo(
        root / "pkg-repo",
        {
            "mkdocs.yml": (
                "site_name: tools/pkg\ntitle: Pkg\nnav:\n  - index.md\n"
                "  - Usage: usage.md\n  - Guides:\n"
                "      - A: how-to/a.md\n      - B: how-to/b.md\n"
            ),
            "docs/index.md": "# Pkg\n\nSee [usage](usage.md).\n",
            "docs/usage.md": _USAGE,
            "docs/how-to/a.md": "# A\n\nBack to [usage](../usage.md).\n",
            # MkDocs Material's own keys, which the site corpus drops.
            "docs/how-to/b.md": (
                "---\ntags: [api, api]\nstatus: new\ntemplate: home.html\n"
                "keywords: [b]\n---\n\n# B\n"
            ),
        },
    )
    skills = _repo(
        root / "skills-repo",
        {
            "skills/alpha/SKILL.md": (
                "---\nname: alpha\ndescription: Covers alpha. More.\n---\n\n"
                "## References\n\n- [flow types](references/flow-types.md)\n"
            ),
            "skills/alpha/references/flow-types.md": "# Flow types\n",
            "skills/alpha/references/price-basis.md": "# Price basis\n",
            "skills/beta/SKILL.md": "---\nname: beta\ndescription: Covers beta.\n---\n",
            "skills/categories.yaml": (
                "sources:\n  - beta\ndomains:\n  debt:\n    - alpha\n"
            ),
        },
    )
    registry = root / "registry"
    files = {
        "sources.yaml": (
            "sources:\n"
            f"  - name: pkg\n    repo: {pkg}\n    path: tools/pkg\n"
            f"  - name: dfo-skills\n    repo: {skills}\n    kind: skill\n"
            "    docs_dir: skills\n    path: skills\n    title: All skills\n"
            "  - name: ext\n    repo: owner/ext\n    kind: external\n"
            "    url: https://ext.example/\n    path: tools/ext\n    title: Ext\n"
        ),
        "hub.yaml": (
            "title: DFO Docs\n"
            "tabs:\n"
            "  - title: Learn\n    icon: note\n    paths: [guide, skills, start]\n"
            "  - title: Packages\n    icon: book\n    paths: [tools]\n"
            "  - title: Blog\n    icon: edit\n    paths: [tech-blog]\n"
            "  - title: Empty\n    icon: edit\n    paths: []\n"
            "nav:\n"
            "  - title: Home\n    page: index.md\n"
            "  - title: Guide\n    children:\n"
            "      - title: Start\n        page: guide/start.md\n"
            "      - title: Next\n        page: guide/next.md\n"
            "  - title: Skills\n    children:\n"
            "      - mount: dfo-skills\n"
            "  - title: Use\n    children:\n"
            "      - title: Use in your agent\n        page: start/add-skills.md\n"
            "  - title: Python packages\n    children:\n"
            "      - title: ODA\n        children:\n          - mount: pkg\n"
            "      - external: ext\n"
            # A heading that opens with a page and has no title takes the page's H1.
            "  - page: tech-blog/index.md\n    children:\n"
            "      - title: First\n        page: tech-blog/first.md\n"
        ),
        "content/hub/index.md": _HOME,
        "content/hub/guide/start.md": _START,
        "content/hub/guide/next.md": _PATTERN,
        "content/hub/start/add-skills.md": "# Use in your agent\n",
        "content/hub/tech-blog/index.md": "---\ntemplate: essay-index\n---\n\n# Blog\n",
        "content/hub/tech-blog/first.md": _ESSAY,
        "content/hub/tech-blog/figures/fig1.svg": _SVG,
        "content/hub/tech-blog/figures/fig1-narrow.svg": _SVG.replace("1", "2"),
        # The home page names the essay's wide figure, which both pages write.
        "content/hub/figures/fig1-narrow.svg": _SVG.replace("1", "3"),
        "roadmap/index.yaml": "- id: data\n  label: Data\n",
        "roadmap/data.yaml": "track: data\ncategories: []\nentries: []\n",
        "required-pages.yaml": _REQUIRED_PAGES,
        "redirects.yaml": _NO_REDIRECTS,
        "baseline-urls.yaml": _BASELINE,
        **(override or {}),
    }
    for name, text in files.items():
        (registry / name).parent.mkdir(parents=True, exist_ok=True)
        (registry / name).write_text(text)
    return registry


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """`(out, site)`: the manifest output and the site corpus of one build."""
    root = tmp_path_factory.mktemp("site")
    registry = _registry(root)
    out, site = root / "out", root / "site"
    argv = ["--repo-root", str(registry), "--out", str(out), "--site-out", str(site)]
    assert main(argv) == 0
    return out, site


def _page(site: Path, file: str) -> tuple[dict[str, str], str]:
    text = (site / file).read_text()
    match = _FRONTMATTER_RE.match(text)
    assert match is not None, file
    return yaml.safe_load(match.group("body")), text[match.end() :].removeprefix("\n")


def test_files_sit_at_their_url_paths(built):
    _, site = built
    files = {path.relative_to(site).as_posix() for path in site.rglob("*")}
    files = {file for file in files if (site / file).is_file()}
    assert files == {
        "corpus.json",
        "roadmap.json",
        "roadmap/data.json",
        "meta.json",
        "index.md",
        "guide/meta.json",
        "guide/start.md",
        "guide/next.md",
        "skills/meta.json",
        "skills/(all-skills)/meta.json",
        "skills/(sources)/meta.json",
        "skills/(domains)/meta.json",
        "skills/(debt)/meta.json",
        "skills/alpha/index.md",
        "skills/alpha/meta.json",
        "skills/alpha/references/meta.json",
        "skills/alpha/references/flow-types.md",
        "skills/alpha/references/price-basis.md",
        "skills/alpha.zip",
        "skills/beta.md",
        "skills/beta.zip",
        "start/meta.json",
        "start/add-skills.md",
        "tools/meta.json",
        "tools/(oda)/meta.json",
        "tools/ext.md",
        "tools/pkg/index.md",
        "tools/pkg/meta.json",
        "tools/pkg/usage.md",
        "tools/pkg/how-to/meta.json",
        "tools/pkg/how-to/a.md",
        "tools/pkg/how-to/b.md",
        "tech-blog/meta.json",
        "tech-blog/index.md",
        "tech-blog/first.md",
        "tech-blog/figures/fig1.svg",
        "tech-blog/figures/fig1-narrow.svg",
        "figures/fig1-narrow.svg",
    }


def test_meta_json_orders_the_nav_with_group_folders_and_external_links(built):
    _, site = built
    metas = {
        path.parent.relative_to(site).as_posix(): json.loads(path.read_text())
        for path in site.rglob("meta.json")
    }
    assert metas == {
        ".": {
            "title": "DFO Docs",
            "pages": ["index", "guide", "skills", "start", "tools", "tech-blog"],
            "tabs": [
                {
                    "title": "Learn",
                    "icon": "note",
                    "paths": ["guide", "skills", "start"],
                },
                {"title": "Packages", "icon": "book", "paths": ["tools"]},
                {"title": "Blog", "icon": "edit", "paths": ["tech-blog"]},
                {"title": "Empty", "icon": "edit", "paths": []},
            ],
        },
        "guide": {"title": "Guide", "pages": ["start", "next"]},
        "skills": {"title": "Skills", "pages": ["(all-skills)"]},
        "start": {"title": "Use", "pages": ["add-skills"]},
        "skills/(all-skills)": {
            "title": "All skills",
            "pages": ["../(sources)", "../(domains)"],
        },
        "skills/(sources)": {"title": "Sources", "pages": ["../beta"]},
        "skills/(domains)": {"title": "Domains", "pages": ["../(debt)"]},
        "skills/(debt)": {"title": "Debt", "pages": ["../alpha"]},
        "skills/alpha": {"title": "alpha", "pages": ["...references"]},
        "skills/alpha/references": {"pages": ["flow-types", "price-basis"]},
        "tools": {
            "title": "Python packages",
            "pages": ["(oda)", "external:[Ext](https://ext.example/)"],
        },
        "tools/(oda)": {"title": "ODA", "pages": ["../pkg"]},
        "tools/pkg": {"title": "Pkg", "pages": ["usage", "how-to"]},
        "tools/pkg/how-to": {"title": "Guides", "pages": ["a", "b"]},
        "tech-blog": {"title": "Blog", "pages": ["first"]},
    }


def test_front_matter_holds_only_contract_keys_as_strings(built):
    _, site = built
    for path in site.rglob("*.md"):
        front, _ = _page(site, path.relative_to(site).as_posix())
        assert set(front) <= _ALLOWED_KEYS, path
        assert {"id", "title"} <= set(front), path
        assert all(
            isinstance(value, str)
            for key, value in front.items()
            if key not in {"tags", "blocks", "home", "keywords"}
        ), path

    start, _ = _page(site, "guide/start.md")
    assert start == {
        "id": "hub/guide/start",
        "title": "Start",
        "description": "Start here.",
        "keywords": ["begin", "onboarding"],
        "source_repo": "DevelopmentFinanceObservatory/docs",
        "source_path": "content/hub/guide/start.md",
    }
    alpha, _ = _page(site, "skills/alpha/index.md")
    assert alpha["kind"] == "skill"
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", alpha["last_modified"])
    # An unquoted source date reads back as its ISO string.
    essay, _ = _page(site, "tech-blog/first.md")
    assert {key: essay[key] for key in ("template", "date", "tags", "status")} == {
        "template": "essay",
        "date": "2026-12-03",
        "tags": ["data model"],
        "status": "draft",
    }
    assert _page(site, "tech-blog/index.md")[0]["template"] == "essay-index"
    pattern, _ = _page(site, "guide/next.md")
    assert (pattern["template"], pattern["blocks"]) == ("pattern", ["guide/start"])
    home, _ = _page(site, "index.md")
    assert (home["template"], home["home"]["jobs"][0]["pages"]) == (
        "home",
        ["guide/start", "guide/next"],
    )
    assert home["home"]["connect"]["pages"] == []
    b, _ = _page(site, "tools/pkg/how-to/b.md")
    assert not {"tags", "status", "template", "keywords"} & set(b)
    ext, body = _page(site, "tools/ext.md")
    assert (ext["kind"], ext["external_url"]) == ("external", "https://ext.example/")
    assert "(https://ext.example/)" in body


def test_bodies_hold_no_level_one_heading(built):
    _, site = built
    parser = MarkdownIt("commonmark")
    for path in site.rglob("*.md"):
        _, body = _page(site, path.relative_to(site).as_posix())
        tags = [
            token.tag for token in parser.parse(body) if token.type == "heading_open"
        ]
        assert "h1" not in tags, path


def test_blocks_become_alerts_and_tab_sets(built):
    _, site = built
    _, start = _page(site, "guide/start.md")
    assert "Keys reset at 00:00 UTC each day." in start
    for alert in (
        "> [!WARNING]\n> **Mind the gap**\n> Figures before 2010 use an older sector list.",
        "> [!CAUTION]\n> Hot.",
        "> [!CAUTION]\n> **Live wire**\n> Do not touch.",
        "> [!NOTE]\n> **Worked example**\n> Sum the flows.",
        "> [!IMPORTANT]\n> **Why two lists?**\n> The sector codes changed.",
        "> [!TIP]\n> **Folded**\n> Hidden by default.",
    ):
        assert f"\n{alert}\n" in start, alert
    assert ':::tabs\n\n::tab{label="uv"}\n\n```bash\nuv add pkg\n```\n\n' in start
    assert '::tab{label="pip"}\n\n```bash\npip install pkg\n```\n\n:::\n' in start
    assert "# A comment, not a heading" in start

    _, usage = _page(site, "tools/pkg/usage.md")
    assert usage == (
        "1. Install it.\n\n"
        "    :::tabs\n\n"
        '    ::tab{label="uv"}\n\n'
        "    ```bash\n    uv add pkg\n    ```\n\n"
        '    ::tab{label="pip"}\n\n'
        "    Into the active environment:\n\n"
        "    ```bash\n    pip install pkg\n    ```\n\n"
        "    :::\n\n"
        "2. Run it.\n"
    )


def test_links_point_at_site_files(built):
    _, site = built
    _, start = _page(site, "guide/start.md")
    assert "[usage shows](../tools/pkg/usage.md#run)" in start
    assert "[/data](/data)" in start
    assert "[the next page](next.md)" in start
    assert "[the package](../tools/pkg/index.md)" in start
    assert "`[x](gone.md)` or ``[y](`gone.md`)``" in start
    assert 'print("[x](next.md)")' in start
    _, home = _page(site, "index.md")
    assert "[the guide](guide/start.md)" in home
    _, essay = _page(site, "tech-blog/first.md")
    assert _NOTES in essay
    _, a = _page(site, "tools/pkg/how-to/a.md")
    assert "[usage](../usage.md)" in a
    _, alpha = _page(site, "skills/alpha/index.md")
    assert "[flow types](references/flow-types.md)" in alpha
    assert "[Download this skill as a zip](../alpha.zip)" in alpha


def test_skill_zip_holds_the_skill_files(built):
    _, site = built
    with zipfile.ZipFile(site / "skills/alpha.zip") as bundle:
        assert bundle.namelist() == [
            "alpha/SKILL.md",
            "alpha/references/flow-types.md",
            "alpha/references/price-basis.md",
        ]


def test_figure_files_sit_at_their_paths_from_the_page(built):
    _, site = built
    assert (site / "tech-blog/figures/fig1.svg").read_text() == _SVG
    narrow = (site / "tech-blog/figures/fig1-narrow.svg").read_text()
    assert narrow == _SVG.replace("1", "2")
    assert (site / "figures/fig1-narrow.svg").read_text() == _SVG.replace("1", "3")


def test_corpus_json_names_the_version_and_redirects(built):
    out, site = built
    corpus = json.loads((site / "corpus.json").read_text())
    manifest = json.loads((out / "manifest.json").read_text())
    stamp = re.sub(r"[-:]", "", manifest["generated_at"])
    assert corpus == {
        "contract_version": 1,
        "version": f"{stamp}-{manifest['generator_commit'][:7]}",
        "generated_at": manifest["generated_at"],
        "generator_commit": manifest["generator_commit"],
        "redirects": [],
    }


def test_roadmap_files_carry_the_corpus_build_fields(built):
    _, site = built
    corpus = json.loads((site / "corpus.json").read_text())
    index = json.loads((site / "roadmap.json").read_text())
    track = json.loads((site / index["tracks"][0]["file"]).read_text())
    for document in (index, track):
        assert document["generated_at"] == corpus["generated_at"]
        assert document["generator_commit"] == corpus["generator_commit"]
    assert index["tracks"] == [
        {"id": "data", "label": "Data", "file": "roadmap/data.json"}
    ]
    assert track["track"] == "data"


def test_site_out_holding_other_files_is_refused_untouched(tmp_path):
    registry = _registry(tmp_path)
    site = tmp_path / "not-a-corpus"
    site.mkdir()
    (site / "keep.txt").write_text("mine")
    argv = ["--repo-root", str(registry), "--out", str(tmp_path / "out")]
    assert main([*argv, "--site-out", str(site)]) == 2
    assert [path.name for path in site.iterdir()] == ["keep.txt"]
    assert not (tmp_path / "out" / "manifest.json").exists()


def _refused(tmp_path: Path, capsys, override: dict[str, str]) -> str:
    """Run a build whose registry carries `override` and return its report and errors.
    The build must exit 3, publish the manifest corpus, and leave `--site-out`
    unwritten."""
    registry = _registry(tmp_path, override=override)
    site = tmp_path / "site"
    argv = ["--repo-root", str(registry), "--out", str(tmp_path / "out")]
    assert main([*argv, "--site-out", str(site)]) == 3
    assert not site.exists()
    assert (tmp_path / "out" / "manifest.json").is_file()
    captured = capsys.readouterr()
    return captured.out + captured.err


@pytest.mark.parametrize(
    "override",
    [
        {"content/hub/guide/next.md": "# Next\n\n[x](gone.md)\n"},
        {
            "content/hub/guide/next.md": (
                "# Next\n\nA [note][^a].\n\n[^a]: See [x](gone.md).\n"
            )
        },
    ],
    ids=["in-text", "in-footnote"],
)
def test_an_unresolved_link_refuses_the_build(tmp_path, capsys, override):
    report = _refused(tmp_path, capsys, override)
    assert "[error]" in report
    assert "links to 'gone.md'" in report


def test_an_archive_past_a_site_limit_refuses_the_build(tmp_path, capsys, monkeypatch):
    # The publish step refuses the same archive, so the build finds it first.
    monkeypatch.setattr("dfo_docs.publish.MAX_ENTRIES", 2)
    report = _refused(tmp_path, capsys, {})
    assert "tar entries" in report


def test_a_page_in_no_tab_refuses_the_build(tmp_path, capsys):
    hub = (_registry(tmp_path / "probe") / "hub.yaml").read_text()
    report = _refused(
        tmp_path,
        capsys,
        {"hub.yaml": hub.replace("paths: [tools]", "paths: []")},
    )
    assert "/docs/tools/pkg/usage is in no tab" in report


@pytest.mark.parametrize(
    ("text", "error"),
    [
        (_ESSAY.replace("date: 2026-12-03\n", ""), "an essay needs a date"),
    ],
    ids=["essay-without-date"],
)
def test_bad_template_front_matter_refuses_the_build(tmp_path, capsys, text, error):
    report = _refused(tmp_path, capsys, {"content/hub/tech-blog/first.md": text})
    assert f"tech-blog/first.md: {error}" in report


def _essay_figure(old: str, new: str) -> dict[str, str]:
    return {"content/hub/tech-blog/first.md": _ESSAY.replace(old, new)}


@pytest.mark.parametrize(
    ("override", "error"),
    [
        (_essay_figure("alt: A frame labelled six blocks.\n", ""), "needs 'alt'"),
        (_essay_figure("stepped: true", "size: big"), "unknown key 'size'"),
        (_essay_figure("stepped: true", "alt: Again"), "repeats the key 'alt'"),
        (_essay_figure("stepped: true", "stepped: maybe"), "is true or false"),
        (_essay_figure("1. *One*", "- *One*"), "needs a numbered list after it"),
        (
            _essay_figure("1. *One*", "1. [One](https://sdmx.org)"),
            "step 1 of a stepped figure must be one paragraph of text",
        ),
        (
            _essay_figure("1. *One*", "1. ![One](figures/fig1.svg)"),
            "step 1 of a stepped figure must be one paragraph of text",
        ),
        (
            _essay_figure("2. Two.", "2. Two https://sdmx.org."),
            "step 2 of a stepped figure must be one paragraph of text",
        ),
        (
            _essay_figure("2. Two.", "2. Two www.sdmx.org."),
            "step 2 of a stepped figure must be one paragraph of text",
        ),
        (
            _essay_figure("2. Two.", "2. Two a@sdmx.org."),
            "step 2 of a stepped figure must be one paragraph of text",
        ),
        (
            _essay_figure("2. Two.", "2. [Two][^across]"),
            "step 2 of a stepped figure must be one paragraph of text",
        ),
        (
            _essay_figure("2. Two.", "2. Two <kbd>2</kbd>."),
            "step 2 of a stepped figure must be one paragraph of text",
        ),
        (
            _essay_figure("2. Two.", "2. Two\\\n   lines."),
            "step 2 of a stepped figure must be one paragraph of text",
        ),
        (
            _essay_figure("2. Two.", "2. Two.\n\n   More."),
            "step 2 of a stepped figure must be one paragraph of text",
        ),
        (
            _essay_figure("2. Two.", "2. Two.\n   - Nested."),
            "step 2 of a stepped figure must be one paragraph of text",
        ),
        (
            _essay_figure("2. Two.", "2."),
            "step 2 of a stepped figure must be one paragraph of text",
        ),
        (
            _essay_figure("shows it can be done.", "shows it.\n\n    More."),
            "the note [^across] must be one paragraph",
        ),
        (
            {
                "content/hub/tech-blog/first.md": _ESSAY.replace(
                    "[across publishers][^across]", "[across publishers][^ACROSS]"
                ).replace("shows it can be done.", "shows it.\n\n    More.")
            },
            "the note [^ACROSS] must be one paragraph",
        ),
        (
            _essay_figure("2. Two.", "2. [Two][^ACROSS]"),
            "step 2 of a stepped figure must be one paragraph of text",
        ),
        (
            _essay_figure("wide: figures/", "wide: /figures/"),
            "'wide' path '/figures/fig1.svg' is absolute",
        ),
        (
            _essay_figure("wide: figures/", "wide: ../../"),
            "'wide' path '../../fig1.svg' leaves the corpus",
        ),
        (
            _essay_figure("wide: figures/", "wide: ../../../../"),
            "'wide' path '../../../../fig1.svg' leaves the corpus",
        ),
        (
            _essay_figure("narrow: figures/fig1-narrow.svg", "narrow: index.md"),
            "'narrow' path 'index.md' does not end in .svg",
        ),
        (
            _essay_figure("figures/fig1-narrow.svg", "figures/gone.svg"),
            "'narrow' path 'figures/gone.svg' names no file",
        ),
        (
            {
                "content/hub/tech-blog/figures/fig1.svg": "<svg>"
                + " " * 1024 * 1024
                + "</svg>"
            },
            "over 1,048,576",
        ),
        (
            {
                "content/hub/tech-blog/figures/fig1.svg": "<svg><script>alert(1)</script></svg>"
            },
            "holds the element <script>",
        ),
    ],
    ids=[
        "no-alt",
        "unknown-key",
        "repeated-key",
        "stepped-not-boolean",
        "stepped-without-list",
        "step-with-link",
        "step-with-image",
        "step-with-bare-url",
        "step-with-www-address",
        "step-with-email-address",
        "step-with-note",
        "step-with-html",
        "step-with-hard-break",
        "step-of-two-paragraphs",
        "step-with-nested-list",
        "empty-step",
        "note-of-two-paragraphs",
        "note-label-in-other-case",
        "step-with-note-label-in-other-case",
        "absolute",
        "leaves-site-corpus",
        "leaves-both-corpora",
        "not-svg",
        "missing-file",
        "over-size",
        "script",
    ],
)
def test_a_figure_the_site_refuses_refuses_the_build(tmp_path, capsys, override, error):
    report = _refused(tmp_path, capsys, override)
    assert error in report
    assert "tech-blog/first.md" in report


def test_two_figure_files_at_one_site_file_refuse_the_build(tmp_path, capsys):
    # `guide.md` has pages below it, so its site file is `guide/index.md`, and its
    # `figures/` resolves beside `guide.md` in the manifest corpus and inside
    # `guide/` in the site corpus, where `guide/start.md` writes other bytes.
    hub = (_registry(tmp_path / "probe") / "hub.yaml").read_text()
    figure = "```figure\nwide: figures/a.svg\nnarrow: figures/a.svg\nalt: A\n```\n"
    report = _refused(
        tmp_path,
        capsys,
        {
            "hub.yaml": hub.replace(
                "  - title: Guide\n    children:", "  - page: guide.md\n    children:"
            ),
            "content/hub/guide.md": f"# Guide\n\n{figure}",
            "content/hub/figures/a.svg": _SVG,
            "content/hub/guide/start.md": f"{_START}\n{figure}",
            "content/hub/guide/figures/a.svg": _SVG.replace("1", "2"),
        },
    )
    assert "writes guide/figures/a.svg" in report


def test_a_pattern_block_naming_no_page_refuses_the_build(tmp_path, capsys):
    report = _refused(
        tmp_path,
        capsys,
        {"content/hub/guide/next.md": _PATTERN.replace("guide/start", "guide/gone")},
    )
    assert "guide/next.md: block 'guide/gone' names no page" in report


def test_redirects_are_copied_into_corpus_json(tmp_path):
    registry = _registry(
        tmp_path,
        override={
            "redirects.yaml": ("redirects:\n  - from: guide/old\n    to: guide/next\n")
        },
    )
    site = tmp_path / "site"
    argv = ["--repo-root", str(registry), "--out", str(tmp_path / "out")]
    assert main([*argv, "--site-out", str(site)]) == 0
    corpus = json.loads((site / "corpus.json").read_text())
    assert corpus["redirects"] == [{"from": "guide/old", "to": "guide/next"}]


def test_a_redirect_to_no_page_refuses_the_build(tmp_path, capsys):
    report = _refused(
        tmp_path,
        capsys,
        {"redirects.yaml": "redirects:\n  - from: guide/old\n    to: guide/none\n"},
    )
    assert "target is not a page" in report


def test_a_redirect_from_a_page_refuses_the_build(tmp_path, capsys):
    report = _refused(
        tmp_path,
        capsys,
        {"redirects.yaml": "redirects:\n  - from: guide/next\n    to: guide/start\n"},
    )
    assert "source is still a page" in report


def test_a_missing_required_page_refuses_the_build(tmp_path, capsys):
    report = _refused(
        tmp_path,
        capsys,
        {"required-pages.yaml": "pages:\n  - path: build/share\n"},
    )
    assert "/docs/build/share" in report


@pytest.mark.parametrize("file", ["required-pages.yaml", "baseline-urls.yaml"])
def test_an_unreadable_url_list_refuses_only_the_site_corpus(tmp_path, capsys, file):
    report = _refused(tmp_path, capsys, {file: "pages: [\n"})
    assert file in report


def test_a_dropped_baseline_url_refuses_the_build(tmp_path, capsys):
    report = _refused(
        tmp_path,
        capsys,
        {"baseline-urls.yaml": "pages:\n  - path: guide/gone\nfiles: []\n"},
    )
    assert "/docs/guide/gone" in report
