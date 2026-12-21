"""Check a written site corpus against the rules the website cannot recover from.

`check_site_files` reads the files `site_corpus.build_site_corpus` wrote to its staging
directory and returns one error `Finding` for each rule the corpus breaks: raw HTML
outside code, a page no `meta.json` lists, a page the site links to from outside the
docs that is missing, a redirect whose target is not a page, a baseline URL that the
corpus neither serves nor redirects, a break in the tab rules of the root `meta.json`
`tabs` list, essay, pattern and home front matter (`TEMPLATE_KEYS`) the site's
templates cannot read, `keywords` that are not a list of distinct strings, pattern
`blocks` that name no page, and a hub home whose `home` block is missing, malformed or
names no page. The lists these read, `required-pages.yaml`, `redirects.yaml` and
`baseline-urls.yaml`, sit at the repository root. `load_required_pages`,
`load_redirects` and `load_baseline` read them. `load_tabs` reads the `tabs` list in
`hub.yaml`, which the build writes into the root `meta.json`.

A redirect whose source is still a page is pending. `check_site_files` warns of it, and
`active_redirects` leaves it out of what `corpus.json` carries, so a redirect row can
land in `redirects.yaml` before the source repository removes the page and takes effect
in the first build without it. `check_baseline` runs the baseline check on its own,
which the publisher repeats on a version it promotes.
"""

from __future__ import annotations

import datetime
import json
import posixpath
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from markdown_it import MarkdownIt
from mdit_py_plugins.footnote import footnote_plugin

from dfo_docs.guards import Finding, Severity
from dfo_docs.normalise import FRONTMATTER_RE
from dfo_docs.yaml_errors import describe_yaml_error

META_FILE = "meta.json"
REQUIRED_PAGES_FILE = "required-pages.yaml"
REDIRECTS_FILE = "redirects.yaml"
BASELINE_FILE = "baseline-urls.yaml"

# The front matter keys of the site's essay templates. `template` is `essay` for an essay
# or `essay-index` for the page that lists them, which is `ESSAY_INDEX_FILE` alone; an
# essay needs `date` and may set the rest. See docs/contracts/docs-corpus.md ("Essays").
ESSAY_KEYS = ("template", "date", "author", "tags", "status")
ESSAY_INDEX_FILE = "tech-blog/index.md"

# The front matter keys of the site's pattern templates. `template` is `pattern` for a
# pattern or `pattern-index` for the page that lists them, which is `PATTERN_INDEX_FILE`
# alone; a pattern may set `status: draft` and `blocks`, a list of the page paths it
# combines. See docs/contracts/docs-corpus.md ("Patterns").
PATTERN_KEYS = ("template", "status", "blocks")
PATTERN_INDEX_FILE = "build/patterns/index.md"

# The front matter keys of the docs home. `template` is `home` on `HOME_FILE` alone, which
# must set it and the `home` block of the home's heading, jobs and connect panel. See
# docs/contracts/docs-corpus.md ("Home").
HOME_KEYS = ("template", "home")
HOME_FILE = "index.md"

# `template: tab-index` sets no key besides `template` and belongs to the `index.md` of the
# first `paths` entry of a tab in the root `meta.json`. See docs/contracts/docs-corpus.md
# ("Tabs").
_HOME_BLOCK_KEYS = ("heading", "jobs", "connect")
_HOME_JOB_KEYS = ("name", "title", "lede", "pages")
_HOME_CONNECT_KEYS = ("title", "text", "pages")

TEMPLATES = (
    "essay",
    "essay-index",
    "pattern",
    "pattern-index",
    "home",
    "tab-index",
)
# Every template key the build copies from a hub page into the site corpus.
TEMPLATE_KEYS = tuple(dict.fromkeys((*ESSAY_KEYS, *PATTERN_KEYS, *HOME_KEYS)))
# The keys any hub page may set, whatever its template, which the build also copies.
# `keywords` is a list of words the site's docs search matches as it matches the title.
# See docs/contracts/docs-corpus.md ("Pages").
PAGE_KEYS = ("keywords",)
# The templates that may set each key other than `template`.
_TEMPLATES_OF = {
    key: tuple(
        name
        for name, keys in (
            ("essay", ESSAY_KEYS),
            ("pattern", PATTERN_KEYS),
            ("home", HOME_KEYS),
        )
        if key in keys
    )
    for key in TEMPLATE_KEYS[1:]
}

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# GFM footnotes, as the site reads them, so HTML in a footnote's indented second
# paragraph is HTML. With `footnote_tail` off, each definition stays where it is
# written, with its line numbers, referenced or not.
_MARKDOWN = (
    MarkdownIt("commonmark").use(footnote_plugin, inline=False).disable("footnote_tail")
)
_HTML_TOKENS = {"html_block", "html_inline"}


class SiteChecksError(RuntimeError):
    """`required-pages.yaml`, `redirects.yaml` or `baseline-urls.yaml` is missing or
    malformed."""


@dataclass(frozen=True)
class Redirect:
    """A moved page, as page paths without a leading slash."""

    source: str
    target: str


@dataclass(frozen=True)
class Baseline:
    """The URLs the site must keep answering, from
    `baseline-urls.yaml`: page paths and served file names, relative to `/docs`."""

    pages: tuple[str, ...]
    files: tuple[str, ...]


@dataclass(frozen=True)
class Tab:
    """One area tab of the docs site: a title, an icon name, and the folder or page
    paths, relative to `/docs`, whose pages belong to it."""

    title: str
    icon: str
    paths: tuple[str, ...]


def load_required_pages(path: Path) -> tuple[str, ...]:
    """The page paths in `required-pages.yaml`, from its `pages` list of `path` rows.

    Raises:
        SiteChecksError: the file is missing, is not YAML, or has a row without a
            string `path`.
    """
    return _paths(path, _read(path), key="pages")


def load_baseline(path: Path) -> Baseline:
    """The pages and files in `baseline-urls.yaml`, from its `pages` and `files` lists
    of `path` rows.

    Raises:
        SiteChecksError: the file is missing, is not YAML, or has a row without a
            string `path`.
    """
    data = _read(path)
    return Baseline(
        pages=_paths(path, data, key="pages"), files=_paths(path, data, key="files")
    )


def load_redirects(path: Path) -> tuple[Redirect, ...]:
    """The redirects in `redirects.yaml`, from its `redirects` list of `from` and `to`
    rows.

    Raises:
        SiteChecksError: the file is missing, is not YAML, or has a row without a
            string `from` and `to`.
    """
    redirects: list[Redirect] = []
    for row in _rows(path, _read(path), key="redirects"):
        source, target = row.get("from"), row.get("to")
        if not isinstance(source, str) or not isinstance(target, str):
            raise SiteChecksError(f"{path}: every row needs a string from and to")
        redirects.append(Redirect(_page_path(source), _page_path(target)))
    return tuple(redirects)


def load_tabs(path: Path) -> tuple[Tab, ...]:
    """The tabs in `hub.yaml`, from its `tabs` list of `title`, `icon` and `paths`
    rows.

    Raises:
        SiteChecksError: the file is missing, is not YAML, or a row lacks a string
            `title` and `icon` or a `paths` list of strings.
    """
    tabs: list[Tab] = []
    for row in _rows(path, _read(path), key="tabs"):
        title, icon, paths = row.get("title"), row.get("icon"), row.get("paths")
        if (
            not isinstance(title, str)
            or not isinstance(icon, str)
            or not isinstance(paths, list)
            or not all(isinstance(entry, str) for entry in paths)
        ):
            raise SiteChecksError(
                f"{path}: every tab needs a string title and icon and a paths list "
                f"of strings: {row!r}"
            )
        tabs.append(Tab(title, icon, tuple(_page_path(entry) for entry in paths)))
    return tuple(tabs)


def check_site_files(
    out_dir: Path,
    *,
    required_pages: Sequence[str],
    redirects: Sequence[Redirect],
    baseline: Baseline,
) -> list[Finding]:
    """Errors for the corpus in `out_dir` that breaks a rule the site relies on, and a
    warning for each of `redirects` whose source is still a page.

    The baseline check sees only `active_redirects`, the redirects `corpus.json` carries.
    """
    pages = corpus_page_paths(out_dir)
    findings = _raw_html(out_dir)
    findings.extend(_unlisted_pages(out_dir))
    findings.extend(_tab_findings(out_dir, pages))
    findings.extend(_essay_findings(out_dir, _tab_landings(out_dir)))
    findings.extend(_pattern_findings(out_dir, pages))
    findings.extend(_home_findings(out_dir, pages))
    findings.extend(
        Finding(
            Severity.ERROR,
            f"the website links to /docs/{path}, which is not a page in the corpus; "
            f"it is listed in {REQUIRED_PAGES_FILE}",
            path=path,
        )
        for path in required_pages
        if path not in pages
    )
    for redirect in redirects:
        if redirect.target not in pages:
            findings.append(
                Finding(
                    Severity.ERROR,
                    f"redirect {redirect.source!r} to {redirect.target!r}: the target "
                    f"is not a page in the corpus; fix {REDIRECTS_FILE}",
                    path=redirect.target,
                )
            )
        if redirect.source in pages:
            findings.append(
                Finding(
                    Severity.WARNING,
                    f"redirect {redirect.source!r} to {redirect.target!r} is pending: "
                    "the source is still a page in the corpus, so corpus.json leaves "
                    "the redirect out until the page goes",
                    path=redirect.source,
                )
            )
    files = {
        file.relative_to(out_dir).as_posix()
        for file in out_dir.rglob("*")
        if file.is_file() and file.suffix == ".zip"
    }
    findings.extend(
        check_baseline(
            baseline,
            pages=pages,
            files=files,
            redirects=active_redirects(redirects, pages=pages),
        )
    )
    return findings


def active_redirects(
    redirects: Iterable[Redirect], *, pages: Iterable[str]
) -> tuple[Redirect, ...]:
    """The `redirects` whose source is not among `pages`, which `corpus.json` carries.

    A redirect from a page that still exists would shadow that page, so it waits until the
    page leaves the corpus.
    """
    present = set(pages)
    return tuple(redirect for redirect in redirects if redirect.source not in present)


def check_baseline(
    baseline: Baseline,
    *,
    pages: Iterable[str],
    files: Iterable[str],
    redirects: Iterable[Redirect],
) -> list[Finding]:
    """An error for each baseline page that is neither among `pages` nor the source of
    one of `redirects`, and for each baseline file not among the served `files`."""
    kept = set(pages) | {redirect.source for redirect in redirects}
    served = set(files)
    findings = [
        Finding(
            Severity.ERROR,
            f"production served /docs/{path}, and the corpus neither serves nor "
            f"redirects it; it is listed in {BASELINE_FILE}",
            path=path,
        )
        for path in baseline.pages
        if path not in kept
    ]
    findings.extend(
        Finding(
            Severity.ERROR,
            f"production served /docs/{name}, and the corpus does not serve it; it "
            f"is listed in {BASELINE_FILE}",
            path=name,
        )
        for name in baseline.files
        if name not in served
    )
    return findings


def _read(path: Path) -> object:
    try:
        return yaml.safe_load(path.read_text())
    except FileNotFoundError as exc:
        raise SiteChecksError(f"{path}: file not found") from exc
    except yaml.YAMLError as exc:
        raise SiteChecksError(f"{path}: {describe_yaml_error(exc)}") from exc


def _paths(path: Path, data: object, *, key: str) -> tuple[str, ...]:
    """The `path` of each row in the `key` list of `data`, read from `path`."""
    paths: list[str] = []
    for row in _rows(path, data, key=key):
        value = row.get("path")
        if not isinstance(value, str):
            raise SiteChecksError(f"{path}: every row needs a string path: {row!r}")
        paths.append(_page_path(value))
    return tuple(paths)


def _rows(path: Path, data: object, *, key: str) -> list[dict[str, Any]]:
    rows = data.get(key) if isinstance(data, dict) else None
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise SiteChecksError(f"{path}: expected a {key!r} list of mappings")
    return rows


def _page_path(value: str) -> str:
    return value.strip("/")


def page_path(name: str) -> str:
    """The URL path of a page file: `x.md` and `x/index.md` are `x`, and the root
    `index.md` is the empty path."""
    stem = name.removesuffix(".md")
    if stem == "index":
        return ""
    return stem.removesuffix("/index")


def corpus_page_paths(out_dir: Path) -> set[str]:
    """The URL path of every page file under `out_dir`."""
    return {
        page_path(file.relative_to(out_dir).as_posix())
        for file in out_dir.rglob("*.md")
    }


def _raw_html(out_dir: Path) -> list[Finding]:
    """An error for each line of raw HTML outside code, in any page."""
    findings: list[Finding] = []
    for file in sorted(out_dir.rglob("*.md")):
        text = file.read_text()
        match = FRONTMATTER_RE.match(text)
        offset = text[: match.end()].count("\n") if match else 0
        body = text[match.end() :] if match else text
        relative = file.relative_to(out_dir).as_posix()
        lines: set[int] = set()
        for token in _MARKDOWN.parse(body):
            if token.type in _HTML_TOKENS and token.map is not None:
                lines.add(token.map[0] + 1 + offset)
            # Inline tokens carry no line map, so count the line breaks before each one.
            breaks = 0
            for child in token.children or []:
                if child.type in {"softbreak", "hardbreak"}:
                    breaks += 1
                elif child.type in _HTML_TOKENS and token.map is not None:
                    lines.add(token.map[0] + 1 + offset + breaks)
        findings.extend(
            Finding(
                Severity.ERROR,
                f"{relative} holds raw HTML outside a code block on line {line}; "
                "the docs refuse it",
                path=relative,
                line=line,
            )
            for line in sorted(lines)
        )
    return findings


def _unlisted_pages(out_dir: Path) -> list[Finding]:
    """An error for each page file that no `meta.json` reaches, directly, through a
    `../` entry, or through a `...` spread."""
    listed: set[str] = set()
    visited: set[str] = set()

    def read_entries(directory: str) -> list[str]:
        meta = out_dir / directory / META_FILE
        if not meta.is_file():
            return []
        pages = json.loads(meta.read_text()).get("pages", [])
        return [entry for entry in pages if isinstance(entry, str)]

    def walk(directory: str, *, spread: bool = False) -> None:
        # A folder listed by name lists its index page, even when a `...` spread
        # reached the folder first.
        if directory and not spread and (out_dir / directory / "index.md").is_file():
            listed.add(posixpath.join(directory, "index.md"))
        if directory in visited:
            return
        visited.add(directory)
        for entry in read_entries(directory):
            if entry.startswith("external:"):
                continue
            if entry.startswith("..."):
                walk(
                    posixpath.normpath(posixpath.join(directory, entry[3:])),
                    spread=True,
                )
                continue
            target = posixpath.normpath(posixpath.join(directory, entry))
            if (out_dir / f"{target}.md").is_file():
                listed.add(f"{target}.md")
            elif (out_dir / target).is_dir():
                walk(target)

    walk("")
    files = {file.relative_to(out_dir).as_posix() for file in out_dir.rglob("*.md")}
    return [
        Finding(
            Severity.ERROR,
            f"{file} is in no meta.json pages list, so the nav never shows it",
            path=file,
        )
        for file in sorted(files - listed)
        if not _is_external(out_dir / file)
    ]


def _tab_findings(out_dir: Path, pages: set[str]) -> list[Finding]:
    """Errors for the root `meta.json` `tabs` list: a missing or malformed list (a row
    without a title or icon, or a path that is empty or has a slash at either end), a
    path in two tabs, a path that names no page or folder, and a page, other than the
    home page, that no tab path is a prefix of."""
    raw = json.loads((out_dir / META_FILE).read_text()).get("tabs")
    rows = raw if isinstance(raw, list) else []
    tabs: list[Tab] = []
    for row in rows:
        paths = row.get("paths") if isinstance(row, dict) else None
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("title"), str)
            or not row["title"]
            or not isinstance(row.get("icon"), str)
            or not isinstance(paths, list)
            or not all(
                isinstance(entry, str) and _is_tab_path(entry) for entry in paths
            )
        ):
            rows = []
            break
        tabs.append(Tab(row["title"], row["icon"], tuple(paths)))
    if not rows:
        return [
            Finding(
                Severity.ERROR,
                f"the root {META_FILE} needs a non-empty tabs list of title, icon and "
                "paths rows; add it to hub.yaml",
                path=META_FILE,
            )
        ]

    findings: list[Finding] = []
    owner: dict[str, str] = {}
    for tab in tabs:
        for entry in tab.paths:
            if entry in owner:
                findings.append(
                    Finding(
                        Severity.ERROR,
                        f"tab path {entry!r} is in {owner[entry]!r} and in "
                        f"{tab.title!r}; a path belongs to one tab",
                        path=entry,
                    )
                )
            owner.setdefault(entry, tab.title)
            if not any(_within(page, entry) for page in pages):
                findings.append(
                    Finding(
                        Severity.ERROR,
                        f"tab {tab.title!r} lists {entry!r}, which names no page or "
                        "folder of pages in the corpus",
                        path=entry,
                    )
                )
    findings.extend(
        Finding(
            Severity.ERROR,
            f"/docs/{page} is in no tab; add its folder or path to a tab in hub.yaml",
            path=page,
        )
        for page in sorted(pages)
        if page and not any(_within(page, entry) for entry in owner)
    )
    return findings


def _tab_landings(out_dir: Path) -> set[str]:
    """The `index.md` file of the first `paths` entry of each tab in the root `meta.json`.
    `_tab_findings` reports a malformed list, so a malformed row adds no landing."""
    raw = json.loads((out_dir / META_FILE).read_text()).get("tabs")
    rows = raw if isinstance(raw, list) else []
    return {
        f"{row['paths'][0]}/index.md"
        for row in rows
        if isinstance(row, dict)
        and isinstance(row.get("paths"), list)
        and row["paths"]
        and isinstance(row["paths"][0], str)
    }


def _essay_findings(out_dir: Path, landings: set[str]) -> list[Finding]:
    """An error for each page whose template keys break the contract's rules."""
    findings: list[Finding] = []
    for file in sorted(out_dir.rglob("*.md")):
        match = FRONTMATTER_RE.match(file.read_text())
        front = yaml.safe_load(match.group("body")) if match is not None else None
        if not isinstance(front, dict):
            continue
        relative = file.relative_to(out_dir).as_posix()
        findings.extend(
            Finding(Severity.ERROR, f"{relative}: {problem}", path=relative)
            for problem in (
                *_essay_problems(front, file=relative, landings=landings),
                *_keyword_problems(front),
            )
        )
    return findings


def _keyword_problems(front: dict[str, Any]) -> list[str]:
    """What is wrong with the `keywords` of a page's front matter."""
    keywords = front.get("keywords")
    if keywords is None:
        return []
    if not (
        isinstance(keywords, list)
        and all(isinstance(keyword, str) and keyword.strip() for keyword in keywords)
    ):
        return ["keywords must be a list of non-empty strings"]
    if len(set(keywords)) != len(keywords):
        return ["keywords must not repeat a keyword"]
    return []


def _essay_problems(
    front: dict[str, Any], *, file: str, landings: set[str]
) -> list[str]:
    """What is wrong with the template keys of the front matter of the page at `file`."""
    template = front.get("template")
    if template is not None and template not in TEMPLATES:
        return [f"template must be one of {', '.join(TEMPLATES)}, not {template!r}"]
    index_file = {"essay-index": ESSAY_INDEX_FILE, "home": HOME_FILE}.get(template)
    if index_file is not None and file != index_file:
        return [f"template: {template} belongs to {index_file} alone"]
    if template == "tab-index" and file not in landings:
        return [
            "template: tab-index belongs to the index.md of a tab's first path alone"
        ]
    if template != "essay":
        # `_pattern_problems` checks the values of the pattern's own keys, and
        # `_home_findings` the `home` block.
        allowed = {"pattern": PATTERN_KEYS, "home": HOME_KEYS}.get(template, ())
        return _stray_keys(front, allowed=allowed)

    problems = _stray_keys(front, allowed=ESSAY_KEYS)
    if not _is_iso_date(front.get("date")):
        problems.append("an essay needs a date as YYYY-MM-DD, such as 2026-12-03")
    author = front.get("author")
    if author is not None and not (isinstance(author, str) and author.strip()):
        problems.append("author must be a non-empty string")
    tags = front.get("tags")
    if tags is not None and not (
        isinstance(tags, list)
        and all(isinstance(tag, str) and tag.strip() for tag in tags)
    ):
        problems.append("tags must be a list of non-empty strings")
    elif tags is not None and len(set(tags)) != len(tags):
        problems.append("tags must not repeat a tag")
    status = front.get("status")
    if status is not None and status != "draft":
        problems.append(f"status must be draft, not {status!r}")
    return problems


def _pattern_findings(out_dir: Path, pages: set[str]) -> list[Finding]:
    """An error for each page whose pattern keys break the contract's rules."""
    findings: list[Finding] = []
    for file in sorted(out_dir.rglob("*.md")):
        match = FRONTMATTER_RE.match(file.read_text())
        front = yaml.safe_load(match.group("body")) if match is not None else None
        if not isinstance(front, dict):
            continue
        relative = file.relative_to(out_dir).as_posix()
        findings.extend(
            Finding(Severity.ERROR, f"{relative}: {problem}", path=relative)
            for problem in _pattern_problems(front, file=relative, pages=pages)
        )
    return findings


def _pattern_problems(
    front: dict[str, Any], *, file: str, pages: set[str]
) -> list[str]:
    """What is wrong with the pattern keys of the front matter of the page at `file`.
    `_essay_problems` checks `template` against `TEMPLATES` and names keys a page's
    template does not take."""
    template = front.get("template")
    if template == "pattern-index" and file != PATTERN_INDEX_FILE:
        return [f"template: pattern-index belongs to {PATTERN_INDEX_FILE} alone"]
    if template != "pattern":
        return []

    problems: list[str] = []
    status = front.get("status")
    if status is not None and status != "draft":
        problems.append(f"status must be draft, not {status!r}")
    blocks = front.get("blocks")
    if blocks is None:
        return problems
    if not (
        isinstance(blocks, list)
        and all(isinstance(block, str) and _is_tab_path(block) for block in blocks)
    ):
        problems.append(
            "blocks must be a list of page paths with no slash at either end, "
            "such as build/embed"
        )
        return problems
    if len(set(blocks)) != len(blocks):
        problems.append("blocks must not repeat a page")
    problems.extend(
        f"block {block!r} names no page in the corpus"
        for block in blocks
        if block not in pages
    )
    return problems


def _home_findings(out_dir: Path, pages: set[str]) -> list[Finding]:
    """An error for each way the hub home at `HOME_FILE` breaks the contract's rules for
    `template: home` and its `home` block."""
    file = out_dir / HOME_FILE
    if not file.is_file():
        return []
    match = FRONTMATTER_RE.match(file.read_text())
    front = yaml.safe_load(match.group("body")) if match is not None else None
    if not isinstance(front, dict):
        front = {}
    if front.get("template") != "home" or "home" not in front:
        problems = [f"{HOME_FILE} needs template: home and a home block"]
    else:
        problems = _home_problems(front["home"], pages=pages)
    return [
        Finding(Severity.ERROR, f"{HOME_FILE}: {problem}", path=HOME_FILE)
        for problem in problems
    ]


def _home_problems(home: object, *, pages: set[str]) -> list[str]:
    """What is wrong with the `home` block of the hub home."""
    if not isinstance(home, dict):
        return ["home must be a mapping of heading, jobs and connect"]
    problems = _unknown_keys(home, allowed=_HOME_BLOCK_KEYS, where="home")
    if not _is_text(home.get("heading")):
        problems.append("home.heading must be a non-empty string")
    jobs = home.get("jobs")
    if not (isinstance(jobs, list) and jobs):
        problems.append("home.jobs must be a non-empty list of jobs")
        jobs = []
    for index, job in enumerate(jobs):
        where = f"home.jobs[{index}]"
        if not isinstance(job, dict):
            problems.append(f"{where} must be a mapping of name, title, lede and pages")
            continue
        problems.extend(_unknown_keys(job, allowed=_HOME_JOB_KEYS, where=where))
        problems.extend(
            f"{where}.{key} must be a non-empty string"
            for key in ("name", "title", "lede")
            if not _is_text(job.get(key))
        )
        problems.extend(
            _home_page_problems(
                job.get("pages"), where=f"{where}.pages", pages=pages, empty=False
            )
        )
    connect = home.get("connect")
    if not isinstance(connect, dict):
        problems.append("home.connect must be a mapping of title, text and pages")
        return problems
    problems.extend(
        _unknown_keys(connect, allowed=_HOME_CONNECT_KEYS, where="home.connect")
    )
    problems.extend(
        f"home.connect.{key} must be a non-empty string"
        for key in ("title", "text")
        if not _is_text(connect.get(key))
    )
    problems.extend(
        _home_page_problems(
            connect.get("pages"), where="home.connect.pages", pages=pages, empty=True
        )
    )
    return problems


def _home_page_problems(
    value: object, *, where: str, pages: set[str], empty: bool
) -> list[str]:
    """What is wrong with the list of page paths at `where` in the `home` block. `empty`
    says whether the list may be empty."""
    if not (
        isinstance(value, list)
        and (empty or value)
        and all(isinstance(entry, str) and _is_tab_path(entry) for entry in value)
    ):
        size = "a" if empty else "a non-empty"
        return [
            f"{where} must be {size} list of page paths with no slash at either end, "
            "such as build/embed"
        ]
    problems: list[str] = []
    if len(set(value)) != len(value):
        problems.append(f"{where} must not repeat a page")
    problems.extend(
        f"{where} names {entry!r}, which is no page in the corpus"
        for entry in value
        if entry not in pages
    )
    return problems


def _unknown_keys(
    mapping: dict[Any, Any], *, allowed: Sequence[str], where: str
) -> list[str]:
    """A problem for each key of `mapping` at `where` outside `allowed`."""
    return [
        f"{where} has unknown key {key!r}; it takes {', '.join(allowed)}"
        for key in mapping
        if key not in allowed
    ]


def _is_text(value: object) -> bool:
    """Whether `value` is a string with more than whitespace."""
    return isinstance(value, str) and bool(value.strip())


def _stray_keys(front: dict[str, Any], *, allowed: Sequence[str]) -> list[str]:
    """A problem for each template key in `front` outside `allowed`, naming the templates
    that take it."""
    return [
        f"{key} needs template: {' or '.join(_TEMPLATES_OF[key])}"
        for key in TEMPLATE_KEYS[1:]
        if key in front and key not in allowed
    ]


def _is_iso_date(value: object) -> bool:
    """Whether `value` is a `YYYY-MM-DD` string naming a calendar day."""
    # fromisoformat also reads week dates such as 2026-W49-4, which the site refuses.
    if not isinstance(value, str) or not _ISO_DATE_RE.match(value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _is_tab_path(entry: str) -> bool:
    """Whether `entry` is a non-empty path with no slash at either end, the form the
    site's tab schema accepts."""
    return bool(entry) and not entry.startswith("/") and not entry.endswith("/")


def _within(page: str, entry: str) -> bool:
    """Whether `entry` is `page` or a folder above it, on path-segment boundaries."""
    return page == entry or page.startswith(f"{entry}/")


def _is_external(file: Path) -> bool:
    """Whether the page is `kind: external`, which the nav lists as an `external:` link
    in its folder's `meta.json` instead of as the page."""
    match = FRONTMATTER_RE.match(file.read_text())
    return match is not None and '\nkind: "external"\n' in f"\n{match.group()}"
