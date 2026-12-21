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
import itertools
import json
import posixpath
import re
import shutil
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from markdown_it import MarkdownIt
from markdown_it.token import Token
from mdit_py_plugins.footnote import footnote_plugin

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
    active_redirects,
    check_site_files,
    corpus_page_paths,
)
from dfo_docs.svg import svg_problem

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
# A link reference definition only. The links in a footnote definition's text
# (`[^name]: text`) are inline links.
_REFERENCE_LINK_RE = re.compile(r"^(?P<head>\s*\[(?!\^)[^\]]+\]:\s+)(?P<target>\S+)")
_SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)
_SLUG_RE = re.compile(r"[^a-z0-9]+")

_WWW_ADDRESS_RE = re.compile(r"([\w-]+(?:\.[\w-]+)*)[^\s<]*")


def _www_address(_linkify: object, text: str, position: int) -> int:
    """The length of the address after `www.` at `position` in `text`, or 0. As in GFM,
    an underscore in the last two labels of the domain voids the match."""
    match = _WWW_ADDRESS_RE.match(text, position)
    if match is None or any("_" in label for label in match[1].split(".")[-2:]):
        return 0
    return match.end() - position


def _markdown() -> MarkdownIt:
    """The parser for GFM as the site reads it. GFM has only reference footnotes, so
    the plugin's inline `^[...]` form is off. With `footnote_tail` off, each definition
    stays where it is written, referenced or not. GFM matches a reference to its
    definition case-insensitively and the plugin matches exact labels, so every
    `[^label]` is a reference here and `_footnote_id` matches them as GFM does.
    Autolink literals are `http(s)://` URLs, `www.` addresses and email addresses. A
    bare domain (`example.org`) and an `ftp:` address are text.
    """
    markdown = (
        MarkdownIt("commonmark", {"linkify": True})
        .enable(["table", "linkify"])
        .use(footnote_plugin, inline=False, always_match_refs=True)
        .disable("footnote_tail")
    )
    linkify = markdown.linkify
    assert linkify is not None  # linkify-it-py is installed
    linkify.set({"fuzzy_link": False, "fuzzy_email": True})
    linkify.add("ftp:", None)
    linkify.add("www.", {"validate": _www_address})
    return markdown


_MARKDOWN = _markdown()

# A `figure` fence's keys, and the two that name SVG files. The site reads the fence
# with the same rules and inlines both files in the page.
_FIGURE_KEYS = frozenset({"wide", "narrow", "alt", "stepped"})
_FIGURE_FILE_KEYS = ("wide", "narrow")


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
    `meta.json`, a `figure` fence the site would refuse (see `_copy_figures`), a note
    whose footnote is not one paragraph (`_bad_notes`), and a build with no
    `dfo-docs` commit to version.
    `site_checks.check_site_files` adds the errors for raw HTML, pages no `meta.json`
    lists, a break in the tab rules, a page of `required_pages` missing, a redirect
    whose target is not a page, and a `baseline` page or file the corpus neither serves
    nor redirects, and warns of a redirect whose source is still a page. `corpus.json` carries
    `site_checks.active_redirects`, the redirects whose source is not a page.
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
        findings.extend(
            Finding(
                Severity.ERROR,
                f"{page.id!r}: the note [^{label}] must be one paragraph",
                path=file,
            )
            for label in _bad_notes(body)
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
                    manifest.generated_at,
                    manifest.generator_commit,
                    active_redirects(redirects, pages=corpus_page_paths(out_dir)),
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
    required, and `stepped`, `true` or `false`. A stepped figure needs a numbered list
    straight after it, each item one paragraph of text, emphasis, strong,
    strikethrough and inline code (`_bad_steps`). `wide` and `narrow` are paths
    relative to the page. Each is read from the page's manifest file and written at
    the same path relative to `file`, its site file. A path must be relative, end in
    `.svg`, stay inside the corpus on both sides, and name a file the site inlines
    (`svg.svg_problem`). `written` maps each target already copied to its bytes and
    page id: two pages may write the same bytes at one target, and other bytes there
    are an error.
    """
    if page.corpus_path is None:
        return []
    findings: list[Finding] = []

    def refuse(message: str) -> None:
        findings.append(Finding(Severity.ERROR, f"{page.id!r}: {message}", path=file))

    # Every definition, nested ones too, makes its references footnote references.
    defined = {
        _footnote_id(token.meta["label"])
        for token in _MARKDOWN.parse(body)
        if token.type == "footnote_reference_open"
    }
    for fence, steps in _figure_fences(body):
        fields, problems = _figure_fields(fence)
        for problem in problems:
            refuse(problem)
        if fields.get("stepped") == "true":
            if steps is None:
                refuse("a stepped figure needs a numbered list after it")
            else:
                for number in _bad_steps(steps, defined=defined):
                    refuse(
                        f"step {number} of a stepped figure must be one paragraph of "
                        "text, without links, images, notes or HTML"
                    )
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
            problem = svg_problem(data)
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


def _figure_fences(body: str) -> list[tuple[str, list[Token] | None]]:
    """The content of each fenced code block in `body` whose language is `figure`, and
    the tokens of the numbered list straight after it, as a stepped figure needs, or
    `None` when no numbered list follows."""
    tokens = _MARKDOWN.parse(body)
    return [
        (token.content, _block_at(tokens, index + 1, "ordered_list_open"))
        for index, token in enumerate(tokens)
        if token.type == "fence" and token.info.split()[:1] == ["figure"]
    ]


def _block_at(tokens: list[Token], start: int, opener: str) -> list[Token] | None:
    """The tokens of the block that opens at `tokens[start]`, through its closing
    token, or `None` when no `opener` token is there."""
    if start >= len(tokens) or tokens[start].type != opener:
        return None
    depth = 0
    for end in range(start, len(tokens)):
        depth += tokens[end].nesting
        if depth == 0:
            return tokens[start : end + 1]
    return tokens[start:]


def _children(block: list[Token]) -> list[list[Token]]:
    """The blocks directly inside `block`, each as its tokens."""
    children: list[list[Token]] = []
    depth = 0
    for token in block[1:-1]:
        if depth == 0:
            children.append([])
        children[-1].append(token)
        depth += token.nesting
    return children


def _is_paragraph(block: list[Token]) -> bool:
    return [token.type for token in block] == [
        "paragraph_open",
        "inline",
        "paragraph_close",
    ]


# The inline tokens a step of a stepped figure may hold: text, emphasis, strong,
# strikethrough and inline code, as the site's `STEP_PHRASING` (`readSteps`, in its
# `src/lib/docs/source/remark.ts`) has them. A soft line break is text there.
_STEP_INLINE = frozenset(
    {
        "text",
        "text_special",
        "softbreak",
        "em_open",
        "em_close",
        "strong_open",
        "strong_close",
        "s_open",
        "s_close",
        "code_inline",
    }
)


def _bad_steps(steps: list[Token], *, defined: set[str]) -> list[int]:
    """The 1-based number of each item of a stepped figure's list that is not one
    paragraph of `_STEP_INLINE` tokens, as the site's `readSteps` refuses. A `[^label]`
    whose `_footnote_id` is not in `defined`, the page's footnote ids, is text."""
    bad: list[int] = []
    for number, item in enumerate(_children(steps), start=1):
        blocks = _children(item)
        if not (
            len(blocks) == 1
            and _is_paragraph(blocks[0])
            and all(
                child.type in _STEP_INLINE
                or (
                    child.type == "footnote_ref"
                    and _footnote_id(child.meta["label"]) not in defined
                )
                for child in blocks[0][1].children or []
            )
        ):
            bad.append(number)
    return bad


def _footnote_id(label: str) -> str:
    """A footnote label as GFM compares it, following mdast's `normalizeIdentifier`.
    Runs of whitespace become one space, the ends are trimmed, and case is folded."""
    return re.sub(r"[\t\n\r ]+", " ", label).strip(" ").lower().upper()


def _footnotes(tokens: list[Token]) -> dict[str, bool]:
    """Each top-level footnote definition in `tokens` by `_footnote_id`, and whether it
    is one paragraph. When two definitions share an id the last wins, as in the site's
    `remarkNotes`."""
    found: dict[str, bool] = {}
    for index, token in enumerate(tokens):
        footnote = _block_at(tokens, index, "footnote_reference_open")
        if footnote is not None and token.level == 0:
            blocks = _children(footnote)
            one_paragraph = len(blocks) == 1 and _is_paragraph(blocks[0])
            found[_footnote_id(token.meta["label"])] = one_paragraph
    return found


# A bracketed phrase at the end of a text run, straight before a footnote reference,
# which makes the reference a note: `[across publishers][^note]`. The pattern is the
# site's `NOTE_PHRASE` (`remarkNotes`, in its `src/lib/docs/source/remark.ts`).
_NOTE_PHRASE_RE = re.compile(r"\[[^\[\]]+\]$")


def _bad_notes(body: str) -> list[str]:
    """The label of each note in `body` whose footnote is not one paragraph, as the
    site's `remarkNotes` refuses. A footnote no note uses may hold any blocks."""
    tokens = _MARKDOWN.parse(body)
    one_paragraph = _footnotes(tokens)
    bad: list[str] = []
    for token in tokens:
        children = token.children or []
        for before, ref in itertools.pairwise(children):
            label = ref.meta["label"] if ref.type == "footnote_ref" else None
            if (
                label is not None
                and before.type == "text"
                and _NOTE_PHRASE_RE.search(before.content)
                and not one_paragraph.get(_footnote_id(label), True)
                and label not in bad
            ):
                bad.append(label)
    return bad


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
