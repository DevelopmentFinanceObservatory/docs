"""Write the docs corpus in the layout `docs/contracts/docs-corpus.md` defines.

`build_site_corpus` reads the assembled `Manifest` and the normalised pages the build
wrote under `corpus/`, so this layout and the manifest layout come from the same pages
in the same run. It writes each page at its URL path with the contract's front matter,
one `meta.json` per folder from the manifest's nav tree, each shipping skill's zip at
`<skill path>.zip`, the SVG files each page's `figure` fences name at the same path
relative to the page's new file, and `corpus.json` at the root.

A page body goes through four steps on top of `normalise.normalise_markdown`: admonition
types and collapsible blocks the manifest corpus leaves as written become GitHub alerts,
an alert title on the marker line moves to a bold first line, MkDocs Material tabs
become `:::tabs` sets, and the leading level-1 heading goes, since the site renders the
front matter `title` as the heading. Every link to a docs page, written relative to the
manifest corpus or as an absolute `/docs` path, is rewritten relative to the page's new
file.
"""

from __future__ import annotations

import datetime
import json
import posixpath
import re
import shutil
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from markdown_it import MarkdownIt

from dfo_docs.guards import Finding, Severity
from dfo_docs.manifest import is_hub_page
from dfo_docs.models import Manifest, NavKind, NavNode, Page, PageKind
from dfo_docs.normalise import FRONTMATTER_RE, convert_admonitions
from dfo_docs.site_checks import (
    PAGE_KEYS,
    TEMPLATE_KEYS,
    Baseline,
    Redirect,
    Tab,
    check_site_files,
)

CONTRACT_VERSION = 1
CORPUS_FILE = "corpus.json"
META_FILE = "meta.json"

# Every MkDocs admonition type, mapped onto the five GitHub alert kinds. `abstract` maps
# to IMPORTANT, as in `normalise_markdown`.
_ALERT_KINDS = {
    "note": "NOTE",
    "info": "NOTE",
    "summary": "NOTE",
    "example": "NOTE",
    "quote": "NOTE",
    "abstract": "IMPORTANT",
    "question": "IMPORTANT",
    "important": "IMPORTANT",
    "tip": "TIP",
    "hint": "TIP",
    "success": "TIP",
    "check": "TIP",
    "warning": "WARNING",
    "attention": "WARNING",
    "caution": "CAUTION",
    "danger": "CAUTION",
    "failure": "CAUTION",
    "bug": "CAUTION",
}

_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_TITLED_ALERT_RE = re.compile(
    r"^(?P<prefix>\s*>\s?)\[!(?P<kind>[A-Za-z]+)\][ \t]+(?P<title>\S.*?)\s*$"
)
_MATERIAL_TAB_RE = re.compile(r'^(?P<pad>\s*)===\s+"(?P<label>[^"]*)"\s*$')
_INLINE_LINK_RE = re.compile(r"\]\((?P<target>[^)\s]+)(?P<title>\s+\"[^\"]*\")?\)")
_CODE_SPAN_RE = re.compile(r"(`+).+?\1")
_REFERENCE_LINK_RE = re.compile(r"^(?P<head>\s*\[[^\]]+\]:\s+)(?P<target>\S+)")
_SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)
_SLUG_RE = re.compile(r"[^a-z0-9]+")

_MARKDOWN = MarkdownIt("commonmark").enable("table")

# A `figure` fence's keys, and the two that name SVG files. The site reads the fence
# with the same rules and inlines both files in the page.
_FIGURE_KEYS = frozenset({"wide", "narrow", "alt", "stepped"})
_FIGURE_FILE_KEYS = ("wide", "narrow")
# The site's limit on one figure file, and the content it refuses to inline, since an
# inlined SVG runs in the site's own origin. The patterns match the site's
# `refuseUnsafeSvg` and run on the text after numeric character references decode.
FIGURE_SVG_MAX_BYTES = 1024 * 1024
_UNSAFE_SVG = (
    (re.compile(r"<\s*script\b", re.IGNORECASE), "a <script> element"),
    (re.compile(r"<\s*foreignObject\b", re.IGNORECASE), "a <foreignObject> element"),
    (re.compile(r"[\s\"'/]on[a-z]+\s*=", re.IGNORECASE), "an on* attribute"),
    (re.compile(r"javascript\s*:", re.IGNORECASE), "a javascript: URL"),
)
_HEX_REFERENCE_RE = re.compile(r"&#x([0-9a-f]+);?", re.IGNORECASE)
_DECIMAL_REFERENCE_RE = re.compile(r"&#(\d+);?")
_MAX_CODE_POINT = 0x10FFFF


class SiteCorpusError(RuntimeError):
    """The output directory for the site corpus holds files that are not a corpus."""


def check_site_out(out_dir: Path) -> None:
    """Refuse an output directory that publishing would wipe without it being a corpus.

    Publishing replaces `out_dir` whole, so it must be absent, empty, or hold a
    `corpus.json` from an earlier build.

    Raises:
        SiteCorpusError: `out_dir` holds files and no `corpus.json`.
    """
    if not out_dir.exists():
        return
    if not out_dir.is_dir():
        raise SiteCorpusError(f"--site-out {out_dir} is a file, not a directory")
    if any(out_dir.iterdir()) and not (out_dir / CORPUS_FILE).is_file():
        raise SiteCorpusError(
            f"--site-out {out_dir} holds files and no {CORPUS_FILE}; publishing "
            "replaces the whole directory, so point it at an empty directory or an "
            "earlier site corpus"
        )


def publish_site_corpus(staged: Path, *, out_dir: Path) -> None:
    """Move the staged site corpus to `out_dir`, replacing what `check_site_out`
    allowed to be there."""
    check_site_out(out_dir)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(staged), str(out_dir))


def build_site_corpus(
    manifest: Manifest,
    *,
    manifest_root: Path,
    out_dir: Path,
    root_title: str,
    tabs: Sequence[Tab],
    required_pages: Sequence[str],
    redirects: Sequence[Redirect],
    baseline: Baseline,
) -> list[Finding]:
    """Write the contract layout of `manifest`'s pages to `out_dir`.

    `manifest_root` is the directory each `Page.corpus_path` and `Page.bundle_path` is
    relative to. `root_title` is the root `meta.json` title and `tabs` its `tabs` list. Returns an error for each
    relative or `/docs` link that names no page or file, and for each contract rule the
    pages break: two pages at one file, a level-1 heading below the leading one, a
    group with a landing page and no pages below it, a folder of pages with no
    `meta.json`, a `figure` fence the site would refuse (see `_copy_figures`), and a
    build with no `dfo-docs` commit to version.
    `site_checks.check_site_files` adds the errors for raw HTML, pages no `meta.json`
    lists, a break in the tab rules, a page of `required_pages` missing, a redirect whose target is not a
    page or whose source is a page, and a `baseline` page or file the corpus
    neither serves nor redirects. `redirects` go into `corpus.json`.
    """
    layout = _Layout(manifest.pages)
    findings: list[Finding] = list(layout.findings)
    figures: dict[str, tuple[bytes, str]] = {}

    for page in manifest.pages:
        file = layout.file_of(page)
        body = _body(page, layout, manifest_root, findings)
        text = _front_matter(page, _template_fields(page, manifest_root)) + "\n" + body
        _write(out_dir / file, text)
        findings.extend(
            _copy_figures(
                body,
                page=page,
                file=file,
                manifest_root=manifest_root,
                out_dir=out_dir,
                written=figures,
            )
        )
        if page.bundle_path is not None:
            shutil.copyfile(
                manifest_root / page.bundle_path, out_dir / f"{page.path}.zip"
            )

    folders, nav_findings = _folders(manifest.nav, layout, root_title=root_title)
    findings.extend(nav_findings)
    for directory, folder in folders.items():
        meta: dict[str, object] = {}
        if folder.title is not None:
            meta["title"] = folder.title
        meta["pages"] = folder.pages
        if not directory:
            meta["tabs"] = [
                {"title": tab.title, "icon": tab.icon, "paths": list(tab.paths)}
                for tab in tabs
            ]
        _write(
            out_dir / directory / META_FILE,
            json.dumps(meta, indent=2, ensure_ascii=False) + "\n",
        )
    findings.extend(_folders_without_meta(out_dir))
    findings.extend(
        check_site_files(
            out_dir,
            required_pages=required_pages,
            redirects=redirects,
            baseline=baseline,
        )
    )

    if manifest.generator_commit is None:
        findings.append(
            Finding(
                Severity.ERROR,
                f"{CORPUS_FILE} needs the dfo-docs commit for its version; run the "
                "build from a git checkout",
            )
        )
    else:
        _write(
            out_dir / CORPUS_FILE,
            json.dumps(
                _corpus_json(
                    manifest.generated_at, manifest.generator_commit, redirects
                ),
                indent=2,
            )
            + "\n",
        )
    return findings


def corpus_version(generated_at: str, generator_commit: str) -> str:
    """The corpus version: the build's UTC start as `YYYYMMDDTHHMMSSZ`, a hyphen, and
    the first seven characters of the dfo-docs commit."""
    return f"{re.sub(r'[-:]', '', generated_at)}-{generator_commit[:7]}"


def _corpus_json(
    generated_at: str, generator_commit: str, redirects: Sequence[Redirect]
) -> dict[str, object]:
    return {
        "contract_version": CONTRACT_VERSION,
        "version": corpus_version(generated_at, generator_commit),
        "generated_at": generated_at,
        "generator_commit": generator_commit,
        "redirects": [
            {"from": redirect.source, "to": redirect.target} for redirect in redirects
        ],
    }


# --- Layout ----------------------------------------------------------------------


class _Layout:
    """Where each page's file sits, and the lookups link rewriting needs."""

    def __init__(self, pages: Sequence[Page]) -> None:
        self.by_id = {page.id: page for page in pages}
        self.by_path = {page.path: page for page in pages}
        self.by_corpus_path = {
            page.corpus_path: page for page in pages if page.corpus_path is not None
        }
        self.by_bundle_path = {
            page.bundle_path: page for page in pages if page.bundle_path is not None
        }
        self._parents = {
            "/".join(parts[:end])
            for page in pages
            if page.path
            for parts in [page.path.split("/")]
            for end in range(1, len(parts))
        }
        self.findings: list[Finding] = []
        seen: dict[str, str] = {}
        for page in pages:
            file = self.file_of(page)
            if file in seen:
                self.findings.append(
                    Finding(
                        Severity.ERROR,
                        f"pages {seen[file]!r} and {page.id!r} both write {file}",
                        path=file,
                    )
                )
            seen[file] = page.id

    def file_of(self, page: Page) -> str:
        """`index.md` at the root, `<path>/index.md` for a page with pages below it,
        and `<path>.md` for every other page."""
        if not page.path:
            return "index.md"
        if page.path in self._parents:
            return f"{page.path}/index.md"
        return f"{page.path}.md"

    def nav_target(self, page: Page) -> str:
        """The page as a `meta.json` names it: its file without `.md`, and a folder's
        index as the folder."""
        file = self.file_of(page)
        if file == "index.md":
            return "index"
        return file.removesuffix("/index.md").removesuffix(".md")


# --- Pages -----------------------------------------------------------------------


def _template_fields(page: Page, manifest_root: Path) -> dict[str, object]:
    """The template keys (`TEMPLATE_KEYS`) and page keys (`PAGE_KEYS`) a hub page's front
    matter sets, as YAML read them. `site_checks` checks their values in the written
    corpus. A fetched source's page gets none: MkDocs themes use `tags`, `status` and
    `template` for their own ends."""
    if page.corpus_path is None or not is_hub_page(page):
        return {}
    match = FRONTMATTER_RE.match((manifest_root / page.corpus_path).read_text())
    front = yaml.safe_load(match.group("body")) if match is not None else None
    if not isinstance(front, dict):
        return {}
    return {key: front[key] for key in (*TEMPLATE_KEYS, *PAGE_KEYS) if key in front}


def _front_matter_value(value: object) -> str:
    """`value` as a YAML flow value that reads back as written: a JSON string, list or
    number. An unquoted source date, which YAML reads as a date, becomes its ISO string."""
    if isinstance(value, datetime.date):
        value = value.isoformat()
    return json.dumps(value, ensure_ascii=False, default=str)


def _front_matter(page: Page, template_fields: dict[str, object]) -> str:
    fields: list[tuple[str, object]] = [
        ("id", page.id),
        ("title", page.title),
        ("description", page.description or None),
        *template_fields.items(),
        ("kind", None if page.kind is PageKind.PAGE else page.kind.value),
        ("external_url", page.url),
        ("source_repo", page.source_repo),
        ("source_path", page.source_path),
        ("source_commit", page.source_commit),
        ("last_modified", page.last_modified),
    ]
    # A JSON string is a YAML double-quoted scalar, so every value reads as a string,
    # an essay's `tags`, a pattern's `blocks`, and a page's `keywords` read as lists of
    # strings, and the hub home's `home` block reads as a mapping.
    lines = [
        f"{key}: {_front_matter_value(value)}"
        for key, value in fields
        if value is not None
    ]
    return "---\n" + "\n".join(lines) + "\n---\n"


def _body(
    page: Page, layout: _Layout, manifest_root: Path, findings: list[Finding]
) -> str:
    if page.kind is PageKind.EXTERNAL:
        return f"{page.title} publishes its own documentation at [{page.url}]({page.url}).\n"
    assert page.corpus_path is not None  # every page but an external one has a file
    text = (manifest_root / page.corpus_path).read_text()
    match = FRONTMATTER_RE.match(text)
    if match is not None:
        text = text[match.end() :]

    text = convert_admonitions(text, types=_ALERT_KINDS, collapsible=True)
    text = _untitle_alerts(text)
    text = _material_tabs(text)
    text, extra_h1 = _drop_leading_h1(text)
    file = layout.file_of(page)
    findings.extend(
        Finding(
            Severity.ERROR,
            f"{page.id!r} has a level-1 heading below its title, on line {line}",
            path=file,
            line=line,
        )
        for line in extra_h1
    )
    text = _rewrite_links(
        text, rewrite=lambda target: _rewrite_target(target, page, layout, findings)
    )
    return text.strip("\n") + "\n"


def _untitle_alerts(text: str) -> str:
    """Move a title off an alert's marker line onto a bold first line of its own."""
    out: list[str] = []
    for line, fenced in _lines_outside_fences(text):
        match = None if fenced else _TITLED_ALERT_RE.match(line)
        if match is None:
            out.append(line)
            continue
        prefix = match.group("prefix").rstrip()
        out.append(f"{prefix} [!{match.group('kind').upper()}]")
        out.append(f"{prefix} **{match.group('title')}**")
    return "\n".join(out)


def _material_tabs(text: str) -> str:
    """Turn each run of MkDocs Material `=== "Label"` tabs into a `:::tabs` set.

    A tab's body is every following line indented past its marker, blank lines included,
    dedented by four spaces. Consecutive markers at one indent make one set, and the set
    keeps the marker's indent, so a set inside a list item stays inside it.
    """
    lines = text.split("\n")
    out: list[str] = []
    fenced = False
    index = 0
    while index < len(lines):
        line = lines[index]
        if _FENCE_RE.match(line):
            fenced = not fenced
        match = None if fenced else _MATERIAL_TAB_RE.match(line)
        if match is None:
            out.append(line)
            index += 1
            continue

        pad = match.group("pad")
        out.extend([f"{pad}:::tabs", ""])
        while index < len(lines):
            tab = _MATERIAL_TAB_RE.match(lines[index])
            if tab is None or tab.group("pad") != pad:
                break
            body, index = _indented_body(lines, index + 1, indent=len(pad))
            out.extend([f'{pad}::tab{{label="{tab.group("label")}"}}', ""])
            out.extend(f"{pad}{entry}" if entry else "" for entry in body)
            out.append("")
            while index < len(lines) and not lines[index].strip():
                index += 1
        out.extend([f"{pad}:::", ""])
    return "\n".join(out)


def _indented_body(
    lines: list[str], start: int, *, indent: int
) -> tuple[list[str], int]:
    """The lines after a marker at `indent` that sit past it, dedented by four spaces,
    without leading blank lines, and the index after them. Trailing blank lines are
    left to the caller."""
    body: list[str] = []
    index = start
    while index < len(lines):
        line = lines[index]
        if not line.strip():
            body.append("")
        elif len(line) - len(line.lstrip()) <= indent:
            break
        else:
            body.append(line[indent + 4 :])
        index += 1
    while body and not body[-1]:
        body.pop()
        index -= 1
    while body and not body[0]:
        body.pop(0)
    return body, index


def _drop_leading_h1(text: str) -> tuple[str, list[int]]:
    """Remove a level-1 heading that opens the body. Returns the text and the 1-based
    line of every level-1 heading left in it."""
    tokens = _MARKDOWN.parse(text)
    lines = text.split("\n")
    first = next((token for token in tokens if token.level == 0), None)
    if (
        first is not None
        and first.type == "heading_open"
        and first.tag == "h1"
        and first.map is not None
    ):
        start, end = first.map
        lines = lines[:start] + lines[end:]
        text = "\n".join(lines)
        tokens = _MARKDOWN.parse(text)
    extra = [
        token.map[0] + 1
        for token in tokens
        if token.type == "heading_open" and token.tag == "h1" and token.map is not None
    ]
    return text, extra


def _rewrite_links(text: str, *, rewrite: Callable[[str], str]) -> str:
    """Apply `rewrite` to every inline link target and link reference definition
    outside fenced code and inline code spans."""

    def rewrite_inline(segment: str) -> str:
        return _INLINE_LINK_RE.sub(
            lambda m: f"]({rewrite(m.group('target'))}{m.group('title') or ''})",
            segment,
        )

    out: list[str] = []
    for line, fenced in _lines_outside_fences(text):
        if fenced:
            out.append(line)
            continue
        pieces: list[str] = []
        end = 0
        for span in _CODE_SPAN_RE.finditer(line):
            pieces.extend((rewrite_inline(line[end : span.start()]), span.group()))
            end = span.end()
        pieces.append(rewrite_inline(line[end:]))
        inline = "".join(pieces)
        out.append(
            _REFERENCE_LINK_RE.sub(
                lambda m: m.group("head") + rewrite(m.group("target")), inline
            )
        )
    return "\n".join(out)


def _rewrite_target(
    target: str, page: Page, layout: _Layout, findings: list[Finding]
) -> str:
    """A link target relative to `page`'s new file, or `target` itself when it is
    external, a site path outside `/docs`, an anchor, or names nothing in the corpus
    (an error finding)."""
    path, hash_, fragment = target.partition("#")
    if (
        _SCHEME_RE.match(target)
        or target.startswith(("#", "//"))
        or (path.startswith("/") and not _is_docs_path(path))
    ):
        return target
    from_file = layout.file_of(page)
    to_file = _site_file(path, page, layout)
    if to_file is not None:
        anchor = "" if to_file.endswith(".zip") else f"{hash_}{fragment}"
        return _relative(from_file, to_file) + anchor
    findings.append(
        Finding(
            Severity.ERROR,
            f"{page.id!r} links to {target!r}, which names no page or file in the "
            "corpus",
            path=from_file,
        )
    )
    return target


def _is_docs_path(path: str) -> bool:
    return path == "/docs" or path.startswith("/docs/")


def _site_file(path: str, page: Page, layout: _Layout) -> str | None:
    """The site corpus file a link path names: a `/docs` URL path, or a path relative
    to `page` in the manifest corpus. `None` when it names no page or skill zip."""
    if _is_docs_path(path):
        docs_path = path.removeprefix("/docs").strip("/")
        if docs_path.endswith(".zip"):
            bundle = layout.by_path.get(docs_path.removesuffix(".zip"))
            if bundle is not None and bundle.bundle_path is not None:
                return f"{bundle.path}.zip"
            return None
        hit = layout.by_path.get(docs_path.removesuffix(".md"))
        return layout.file_of(hit) if hit is not None else None
    if page.corpus_path is None:
        return None
    resolved = posixpath.normpath(
        posixpath.join(posixpath.dirname(page.corpus_path), path)
    )
    hit = layout.by_corpus_path.get(resolved)
    if hit is not None:
        return layout.file_of(hit)
    bundle = layout.by_bundle_path.get(resolved)
    return f"{bundle.path}.zip" if bundle is not None else None


def _relative(from_file: str, to_file: str) -> str:
    return posixpath.relpath(to_file, posixpath.dirname(from_file) or ".")


def _lines_outside_fences(text: str) -> list[tuple[str, bool]]:
    """Each line, paired with whether it sits in a fenced code block. Fence lines
    themselves count as fenced."""
    result: list[tuple[str, bool]] = []
    fenced = False
    for line in text.split("\n"):
        if _FENCE_RE.match(line):
            fenced = not fenced
            result.append((line, True))
            continue
        result.append((line, fenced))
    return result


# --- Figures ---------------------------------------------------------------------


def _copy_figures(
    body: str,
    *,
    page: Page,
    file: str,
    manifest_root: Path,
    out_dir: Path,
    written: dict[str, tuple[bytes, str]],
) -> list[Finding]:
    """Copy the SVG files each `figure` fence in `body` names, and return an error for
    each fence or file the site refuses.

    A `figure` fence holds `key: value` lines: `wide`, `narrow` and `alt`, each
    required, and `stepped`, `true` or `false`; a stepped figure needs a numbered list
    straight after it. `wide` and `narrow` are paths relative
    to the page. Each is read from the page's manifest file and written at the same
    path relative to `file`, its site file. A path must be relative, end in `.svg`,
    stay inside the corpus on both sides, and name a file of at most
    `FIGURE_SVG_MAX_BYTES` that holds no script (`_UNSAFE_SVG`), since the site
    inlines it in the page. `written` maps each target already copied to its bytes and
    page id: two pages may write the same bytes at one target, and other bytes there
    are an error.
    """
    if page.corpus_path is None:
        return []
    findings: list[Finding] = []

    def refuse(message: str) -> None:
        findings.append(Finding(Severity.ERROR, f"{page.id!r}: {message}", path=file))

    for fence, list_follows in _figure_fences(body):
        fields, problems = _figure_fields(fence)
        for problem in problems:
            refuse(problem)
        if fields.get("stepped") == "true" and not list_follows:
            refuse("a stepped figure needs a numbered list after it")
        for key in _FIGURE_FILE_KEYS:
            if key not in fields:
                continue
            source, target, problem = _figure_paths(
                fields[key], corpus_path=page.corpus_path, file=file
            )
            if problem is None and not (manifest_root / source).is_file():
                problem = "names no file"
            if problem is not None:
                refuse(f"the figure's {key!r} path {fields[key]!r} {problem}")
                continue
            data = (manifest_root / source).read_bytes()
            problem = _svg_problem(data)
            if problem is not None:
                refuse(f"the figure file {fields[key]!r} {problem}")
                continue
            earlier = written.get(target)
            if earlier is not None and earlier[0] != data:
                refuse(
                    f"the figure file {fields[key]!r} writes {target}, which "
                    f"{earlier[1]!r} writes with other bytes"
                )
                continue
            written[target] = (data, page.id)
            path = out_dir / target
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    return findings


def _figure_fences(body: str) -> list[tuple[str, bool]]:
    """The content of each fenced code block in `body` whose language is `figure`, and
    whether a numbered list follows it straight after, as a stepped figure needs."""
    tokens = _MARKDOWN.parse(body)
    return [
        (
            token.content,
            index + 1 < len(tokens) and tokens[index + 1].type == "ordered_list_open",
        )
        for index, token in enumerate(tokens)
        if token.type == "fence" and token.info.split()[:1] == ["figure"]
    ]


def _figure_fields(fence: str) -> tuple[dict[str, str], list[str]]:
    """A `figure` fence's fields by key, and a problem for each line or field the site
    refuses. A line without a colon is a key with an empty value."""
    fields: dict[str, str] = {}
    problems: list[str] = []
    for line in fence.split("\n"):
        if not line.strip():
            continue
        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if key not in _FIGURE_KEYS:
            problems.append(f"a figure fence has the unknown key {key!r}")
        elif key in fields:
            problems.append(f"a figure fence repeats the key {key!r}")
        else:
            fields[key] = value
    problems.extend(
        f"a figure fence needs {key!r}"
        for key in ("wide", "narrow", "alt")
        if not fields.get(key)
    )
    if fields.get("stepped", "true") not in {"true", "false"}:
        problems.append("a figure fence's 'stepped' is true or false")
    return {key: value for key, value in fields.items() if value}, problems


def _figure_paths(
    path: str, *, corpus_path: str, file: str
) -> tuple[str, str, str | None]:
    """The manifest file and the site file a figure path names, relative to their
    corpus roots, and why the site refuses the path, or `None`.

    The manifest corpus is the top directory of `corpus_path` (`corpus/`), and the
    site corpus is `out_dir` itself.
    """
    source = posixpath.normpath(posixpath.join(posixpath.dirname(corpus_path), path))
    target = posixpath.normpath(posixpath.join(posixpath.dirname(file), path))
    corpus_dir = corpus_path.split("/", 1)[0]
    if posixpath.isabs(path):
        return source, target, "is absolute"
    if not source.startswith(f"{corpus_dir}/") or target.split("/", 1)[0] == "..":
        return source, target, "leaves the corpus"
    if not path.endswith(".svg"):
        return source, target, "does not end in .svg"
    return source, target, None


def _svg_problem(data: bytes) -> str | None:
    """Why the site refuses to inline an SVG file, or `None`."""
    if len(data) > FIGURE_SVG_MAX_BYTES:
        return f"is {len(data):,} bytes, over {FIGURE_SVG_MAX_BYTES:,}"
    text = _decode_references(data.decode("utf-8", errors="replace"))
    for pattern, what in _UNSAFE_SVG:
        if pattern.search(text):
            return f"holds {what}, which the site does not inline"
    return None


def _decode_references(text: str) -> str:
    """`text` with numeric character references decoded, as a browser decodes them
    in an attribute value before it reads the value."""
    text = _HEX_REFERENCE_RE.sub(
        lambda m: chr(min(int(m.group(1), 16), _MAX_CODE_POINT)), text
    )
    return _DECIMAL_REFERENCE_RE.sub(
        lambda m: chr(min(int(m.group(1)), _MAX_CODE_POINT)), text
    )


# --- meta.json -------------------------------------------------------------------


@dataclass
class _Folder:
    title: str | None
    pages: list[str] = field(default_factory=list)


def _folders(
    nav: Sequence[NavNode], layout: _Layout, *, root_title: str
) -> tuple[dict[str, _Folder], list[Finding]]:
    """One `_Folder` per directory, keyed by its path relative to the corpus root.

    A group with a landing page is the folder that page is the index of. A group
    without one takes the common directory of its direct pages, or of all its pages
    when it has no direct ones. When an earlier group already holds that directory, the
    group becomes a `(slug)` folder inside it, listing its entries through `../`.
    Groups are placed parent first, so an outer group claims a directory before an
    inner one.
    """
    findings: list[Finding] = []
    placed: dict[int, str] = {}
    claimed = {""}

    def place(node: NavNode, parent_dir: str) -> None:
        if node.kind is not NavKind.GROUP:
            return
        if node.page_id is not None:
            landing = layout.by_id[node.page_id]
            directory = landing.path
            if layout.file_of(landing) != f"{directory}/index.md":
                findings.append(
                    Finding(
                        Severity.ERROR,
                        f"group {node.title!r} opens with {landing.id!r}, which has no "
                        "pages below its path, so it cannot be the group's folder",
                    )
                )
        else:
            direct = [
                layout.by_id[child.id]
                for child in node.children
                if child.kind is not NavKind.GROUP
            ]
            pages = direct or _descendant_pages(node, layout)
            candidate = _common_dir([posixpath.dirname(page.path) for page in pages])
            directory = (
                posixpath.join(candidate or parent_dir, f"({_slug(node.title)})")
                if candidate in claimed
                else candidate
            )
        if directory in claimed:
            findings.append(
                Finding(
                    Severity.ERROR,
                    f"group {node.title!r} needs the folder {directory or '.'!r}, "
                    "which another group already holds",
                )
            )
        claimed.add(directory)
        placed[id(node)] = directory
        for child in node.children:
            place(child, directory)

    for node in nav:
        place(node, "")

    folders: dict[str, _Folder] = {}

    def entries(directory: str, children: Sequence[NavNode]) -> list[str]:
        result: list[str] = []
        for child in children:
            if child.kind is NavKind.EXTERNAL:
                url = layout.by_id[child.id].url
                result.append(f"external:[{child.title}]({url})")
                continue
            if child.kind is NavKind.GROUP:
                result.append(_relative_dir(directory, placed[id(child)]))
                continue
            rel = _relative_dir(directory, layout.nav_target(layout.by_id[child.id]))
            sub = posixpath.dirname(rel)
            sub_dir = posixpath.join(directory, sub)
            if sub and not sub.startswith("..") and sub_dir not in claimed:
                # A page in a folder no group holds, such as a skill's references/,
                # is listed by that folder's own meta.json and spread in here.
                spread = f"...{sub}"
                if spread not in result:
                    result.append(spread)
                folders.setdefault(sub_dir, _Folder(title=None)).pages.append(
                    posixpath.basename(rel)
                )
                continue
            result.append(rel)
        return result

    def visit(node: NavNode) -> None:
        if node.kind is not NavKind.GROUP:
            return
        directory = placed[id(node)]
        folders[directory] = _Folder(
            title=node.title, pages=entries(directory, node.children)
        )
        for child in node.children:
            visit(child)

    for node in nav:
        visit(node)
    folders[""] = _Folder(title=root_title, pages=entries("", nav))
    return folders, findings


def _descendant_pages(node: NavNode, layout: _Layout) -> list[Page]:
    if node.kind is not NavKind.GROUP:
        return [layout.by_id[node.id]]
    own = [layout.by_id[node.page_id]] if node.page_id is not None else []
    return own + [
        page for child in node.children for page in _descendant_pages(child, layout)
    ]


def _common_dir(directories: Sequence[str]) -> str:
    split = [directory.split("/") if directory else [] for directory in directories]
    if not split:
        return ""
    common: list[str] = []
    for parts in zip(*split, strict=False):
        if any(part != parts[0] for part in parts):
            break
        common.append(parts[0])
    return "/".join(common)


def _relative_dir(directory: str, target: str) -> str:
    return posixpath.relpath(target or ".", directory or ".")


def _slug(title: str) -> str:
    return _SLUG_RE.sub("-", title.lower()).strip("-")


def _folders_without_meta(out_dir: Path) -> list[Finding]:
    """An error for each folder that holds a page and no `meta.json`."""
    folders = {path.parent for path in out_dir.rglob("*.md")}
    return [
        Finding(
            Severity.ERROR,
            f"{folder.relative_to(out_dir).as_posix()} holds pages and no {META_FILE}",
            path=folder.relative_to(out_dir).as_posix(),
        )
        for folder in sorted(folders)
        if not (folder / META_FILE).is_file()
    ]


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
