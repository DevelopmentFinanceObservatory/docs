"""Decide whether the site inlines a figure SVG file.

The site inlines each SVG file a `figure` fence names in the page, where it runs in the
site's own origin, so it parses the file as XML and refuses any file outside an
allowlist: one `svg` root, SVG drawing elements, their presentation attributes, `#id`
references to ids in the file, and style text that loads and runs nothing. This module
ports the accept and refuse rules of the website's `sanitiseSvg`
(`src/lib/docs/source/svg.ts`), so the build refuses a file before it is published.
The site rewrites the file it accepts; this port only decides. Both sides run the cases
in `tests/fixtures/svg-cases.json`.
"""

from __future__ import annotations

import re
from xml.parsers import expat

# The largest SVG file a page inlines, the site's `FIGURE_SVG_MAX_BYTES`.
FIGURE_SVG_MAX_BYTES = 1024 * 1024

_SVG_NAMESPACE = "http://www.w3.org/2000/svg"
_XLINK_NAMESPACE = "http://www.w3.org/1999/xlink"

# Drawing, text, paint server, clipping and filter elements. Script, foreignObject,
# image, a, animation elements and feImage load or run something, so they are absent.
_ELEMENTS = frozenset(
    {
        "svg",
        "g",
        "defs",
        "title",
        "desc",
        "style",
        "symbol",
        "use",
        "path",
        "rect",
        "circle",
        "ellipse",
        "line",
        "polyline",
        "polygon",
        "text",
        "tspan",
        "textPath",
        "clipPath",
        "mask",
        "pattern",
        "marker",
        "linearGradient",
        "radialGradient",
        "stop",
        "filter",
        "feBlend",
        "feColorMatrix",
        "feComponentTransfer",
        "feComposite",
        "feDropShadow",
        "feFlood",
        "feFuncA",
        "feFuncB",
        "feFuncG",
        "feFuncR",
        "feGaussianBlur",
        "feMerge",
        "feMergeNode",
        "feMorphology",
        "feOffset",
    }
)

# Attributes whose value is free text.
_TEXT_ATTRIBUTES = frozenset(
    {"class", "role", "lang", "xml:lang", "xml:space", "aria-hidden", "aria-label"}
)

# Attributes whose value is a list of ids in the file.
_ID_LIST_ATTRIBUTES = frozenset({"aria-labelledby", "aria-describedby"})

# Attributes whose value is one `#id` in the file.
_HREF_ATTRIBUTES = frozenset({"href", "xlink:href"})

# The root's naming attributes, which the site replaces with its own.
_ROOT_REPLACED = frozenset(
    {
        "class",
        "role",
        "aria-label",
        "aria-labelledby",
        "aria-describedby",
        "aria-hidden",
    }
)

# Geometry and presentation attributes, whose values are checked as CSS values:
# `url(#id)` is the only reference they may hold.
_VALUE_ATTRIBUTES = frozenset(
    {
        "style",
        "transform",
        "transform-origin",
        "viewBox",
        "preserveAspectRatio",
        "version",
        "x",
        "y",
        "x1",
        "y1",
        "x2",
        "y2",
        "cx",
        "cy",
        "r",
        "rx",
        "ry",
        "fx",
        "fy",
        "fr",
        "dx",
        "dy",
        "width",
        "height",
        "d",
        "points",
        "pathLength",
        "rotate",
        "textLength",
        "lengthAdjust",
        "startOffset",
        "method",
        "spacing",
        "side",
        "offset",
        "gradientUnits",
        "gradientTransform",
        "spreadMethod",
        "patternUnits",
        "patternContentUnits",
        "patternTransform",
        "clipPathUnits",
        "maskUnits",
        "maskContentUnits",
        "markerWidth",
        "markerHeight",
        "markerUnits",
        "refX",
        "refY",
        "orient",
        "filterUnits",
        "primitiveUnits",
        "in",
        "in2",
        "result",
        "stdDeviation",
        "mode",
        "operator",
        "k1",
        "k2",
        "k3",
        "k4",
        "type",
        "values",
        "tableValues",
        "slope",
        "intercept",
        "amplitude",
        "exponent",
        "radius",
        "fill",
        "fill-opacity",
        "fill-rule",
        "stroke",
        "stroke-width",
        "stroke-linecap",
        "stroke-linejoin",
        "stroke-dasharray",
        "stroke-dashoffset",
        "stroke-miterlimit",
        "stroke-opacity",
        "opacity",
        "color",
        "display",
        "visibility",
        "overflow",
        "clip-path",
        "clip-rule",
        "mask",
        "filter",
        "marker-start",
        "marker-mid",
        "marker-end",
        "stop-color",
        "stop-opacity",
        "flood-color",
        "flood-opacity",
        "color-interpolation",
        "color-interpolation-filters",
        "font-family",
        "font-size",
        "font-style",
        "font-variant",
        "font-weight",
        "letter-spacing",
        "word-spacing",
        "text-anchor",
        "text-decoration",
        "dominant-baseline",
        "alignment-baseline",
        "baseline-shift",
        "writing-mode",
        "paint-order",
        "vector-effect",
        "shape-rendering",
        "text-rendering",
        "pointer-events",
        "mix-blend-mode",
        "isolation",
    }
)

# The characters JavaScript's `\s` and `trim()` match. Python's `\s` and `strip()` differ
# (they match U+0085 and miss U+FEFF), so every pattern and strip here uses this set.
_JS_SPACE_CHARS = (
    "\t\n\v\f\r \u00a0\u1680"
    + "".join(chr(code) for code in range(0x2000, 0x200B))
    + "\u2028\u2029\u202f\u205f\u3000\ufeff"
)
_S = f"[{re.escape(_JS_SPACE_CHARS)}]"

# JavaScript's `\w` and `/i` are ASCII, so every pattern here takes `re.ASCII`.
_DATA_ATTRIBUTE_RE = re.compile(r"data-[a-z0-9-]+", re.ASCII)
_ID_RE = re.compile(r"[A-Za-z_][\w-]*", re.ASCII)
_HREF_RE = re.compile(r"#([A-Za-z_][\w-]*)", re.ASCII)

# CSS functions a value or a rule may call. `url()` is allowed with a `#id` alone.
_CSS_FUNCTIONS = frozenset(
    {
        "url",
        "var",
        "calc",
        "min",
        "max",
        "clamp",
        "rgb",
        "rgba",
        "hsl",
        "hsla",
        "hwb",
        "lab",
        "lch",
        "oklab",
        "oklch",
        "color",
        "color-mix",
        "light-dark",
        "cubic-bezier",
        "steps",
        "linear",
        "translate",
        "translatex",
        "translatey",
        "scale",
        "scalex",
        "scaley",
        "rotate",
        "skew",
        "skewx",
        "skewy",
        "matrix",
        "not",
        "is",
        "where",
        "nth-child",
        "nth-last-child",
        "nth-of-type",
        "nth-last-of-type",
        "blur",
        "brightness",
        "contrast",
        "drop-shadow",
        "grayscale",
        "hue-rotate",
        "invert",
        "saturate",
        "sepia",
    }
)

# The at-rules a `<style>` element may hold, and what their blocks hold.
_AT_RULES = {"media": "rules", "supports": "rules", "keyframes": "keyframes"}

_ASCII_I = re.ASCII | re.IGNORECASE

_REFUSED_CSS = (
    (re.compile(r"\\"), "a CSS escape"),
    (re.compile(r"@import", _ASCII_I), "@import"),
    (re.compile(r"javascript:", _ASCII_I), "a javascript: URL"),
    (re.compile(rf"expression{_S}*\(", _ASCII_I), "a CSS expression()"),
    (re.compile(r"behavior", _ASCII_I), "a CSS behavior"),
    (re.compile(r"-moz-binding", _ASCII_I), "a CSS -moz-binding"),
)

_UNCLOSED_COMMENT_RE = re.compile(r"/\*(?![\s\S]*?\*/)")
_COMMENT_RE = re.compile(r"/\*[\s\S]*?\*/")
_CALL_RE = re.compile(r"([-\w]+)\(", re.ASCII)
_URL_REFERENCE_RE = re.compile(
    rf"url\({_S}*([\"']?)#([A-Za-z_][\w-]*)\1{_S}*\)", _ASCII_I
)
_CSS_STRING_RE = re.compile(r"(\"[^\"]*\"|'[^']*')")
_AT_RULE_RE = re.compile(rf"{_S}*@([-\w]+)", re.ASCII)


def _js_trim(value: str) -> str:
    """`value` stripped as JavaScript's `trim()` does."""
    return value.strip(_JS_SPACE_CHARS)


# Elements whose content is text alone.
_TEXT_ONLY = frozenset({"title", "desc", "style"})


class _RefusalError(Exception):
    """What a figure file holds that the site refuses."""


def svg_problem(data: bytes) -> str | None:
    """Why the site refuses to inline the SVG file `data`, or `None`.

    The file must be at most `FIGURE_SVG_MAX_BYTES`, well-formed XML with one `svg`
    root after an optional byte order mark, whitespace, XML declaration, doctype without
    declarations, and comments, and hold nothing outside the site's allowlist.
    """
    if len(data) > FIGURE_SVG_MAX_BYTES:
        return f"is {len(data):,} bytes, over {FIGURE_SVG_MAX_BYTES:,}"
    try:
        # The site drops one byte order mark, and its parser then accepts XML
        # whitespace before the declaration, which expat refuses.
        text = data.decode("utf-8", errors="replace").removeprefix("\ufeff")
        _check(text.lstrip(" \t\r\n"))
    except _RefusalError as refusal:
        return f"holds {refusal}, which the site does not inline"
    return None


def _check(svg: str) -> None:
    parser = expat.ParserCreate()
    ids: set[str] = set()
    references: set[str] = set()
    open_elements: list[str] = []
    style_text: list[str] | None = None
    roots = 0

    def start_doctype(
        _name: str, system_id: str | None, public_id: str | None, internal: int
    ) -> None:
        # The site refuses any doctype text holding "[", in an id as well.
        if internal or "[" in (system_id or "") or "[" in (public_id or ""):
            raise _RefusalError("a doctype with declarations")

    def processing_instruction(target: str, _data: str) -> None:
        raise _RefusalError(f"the processing instruction <?{target}?>")

    def entity(name: str, *_args: object) -> None:
        raise _RefusalError(f"the entity &{name};")

    def external_entity(*_args: object) -> int:
        raise _RefusalError("an external entity")

    def start_element(name: str, attributes: dict[str, str]) -> None:
        nonlocal roots, style_text
        root = not open_elements
        if root:
            roots += 1
            if roots > 1:
                raise _RefusalError("a second root element")
            if name != "svg":
                raise _RefusalError(f"the root element <{name}>, which is not <svg>")
        if name not in _ELEMENTS:
            raise _RefusalError(f"the element <{name}>")
        if open_elements and open_elements[-1] in _TEXT_ONLY:
            raise _RefusalError(f"an element inside <{open_elements[-1]}>")
        for attribute, value in attributes.items():
            _check_attribute(
                name, attribute, value, root=root, ids=ids, references=references
            )
        open_elements.append(name)
        if name == "style":
            style_text = []

    def end_element(name: str) -> None:
        nonlocal style_text
        if name == "style" and style_text is not None:
            _check_stylesheet("".join(style_text), references)
            style_text = None
        open_elements.pop()

    def character_data(text: str) -> None:
        # Expat reports text outside the root as an error before this handler runs.
        if style_text is not None:
            style_text.append(text)

    parser.StartDoctypeDeclHandler = start_doctype
    parser.ProcessingInstructionHandler = processing_instruction
    # A doctype with an external subset leaves entities it cannot resolve to these
    # handlers, and an internal subset is refused before any entity it declares.
    parser.EntityDeclHandler = entity
    parser.SkippedEntityHandler = entity
    parser.ExternalEntityRefHandler = external_entity
    parser.StartElementHandler = start_element
    parser.EndElementHandler = end_element
    parser.CharacterDataHandler = character_data
    try:
        parser.Parse(svg, True)
    except expat.ExpatError as exc:
        raise _RefusalError(
            f"XML that does not parse ({expat.ErrorString(exc.code)})"
        ) from exc
    if not roots:
        raise _RefusalError("no root element")
    missing = sorted(references - ids)
    if missing:
        raise _RefusalError(
            f"a reference to #{missing[0]}, which the file does not define"
        )


def _check_attribute(
    element: str,
    name: str,
    value: str,
    *,
    root: bool,
    ids: set[str],
    references: set[str],
) -> None:
    """Refuse an attribute outside the allowlist, and record its id or references."""
    if name == "xmlns" or name.startswith("xmlns:"):
        expected = {"xmlns": _SVG_NAMESPACE, "xmlns:xlink": _XLINK_NAMESPACE}.get(name)
        if value != expected:
            raise _RefusalError(f'the namespace {name}="{value}"')
        return
    if root and name in _ROOT_REPLACED:
        return
    if name == "id":
        if not _ID_RE.fullmatch(value):
            raise _RefusalError(f'the id "{value}"')
        if value in ids:
            raise _RefusalError(f'the id "{value}" twice')
        ids.add(value)
    elif name in _TEXT_ATTRIBUTES or _DATA_ATTRIBUTE_RE.fullmatch(name):
        return
    elif name in _ID_LIST_ATTRIBUTES:
        # As in JavaScript's `value.trim().split(/\s+/)`, an empty value is one empty id.
        for reference in re.split(f"{_S}+", _js_trim(value)):
            if not _ID_RE.fullmatch(reference):
                raise _RefusalError(f'the {name} "{value}"')
            references.add(reference)
    elif name in _HREF_ATTRIBUTES:
        match = _HREF_RE.fullmatch(_js_trim(value))
        if match is None:
            raise _RefusalError(f'the {name} "{value}", which is not a #id in the file')
        references.add(match.group(1))
    elif name in _VALUE_ATTRIBUTES:
        _check_css(value, references)
    else:
        raise _RefusalError(f"the attribute {name} on <{element}>")


def _check_css(css: str, references: set[str]) -> str:
    """`css` without its comments, after refusing a function outside
    `_CSS_FUNCTIONS`, a `url()` that is not a `#id`, and the patterns in
    `_REFUSED_CSS`. Records each `url(#id)`."""
    if _UNCLOSED_COMMENT_RE.search(css):
        raise _RefusalError("an unclosed CSS comment")
    text = _COMMENT_RE.sub("", css)
    for pattern, what in _REFUSED_CSS:
        if pattern.search(text):
            raise _RefusalError(what)
    for call in _CALL_RE.finditer(text):
        name = call.group(1).lower()
        if name not in _CSS_FUNCTIONS:
            raise _RefusalError(f"the CSS function {name}()")
        if name == "url" and not _URL_REFERENCE_RE.match(text, call.start()):
            raise _RefusalError("a url() that is not a #id in the file")
    references.update(match.group(2) for match in _URL_REFERENCE_RE.finditer(text))
    return text


def _check_selectors(selectors: str) -> None:
    """Refuse an empty selector in a style rule's comma list, as the site's
    `scopeSelectors` does."""
    selector_list = [""]
    depth = 0
    for index, token in enumerate(_CSS_STRING_RE.split(selectors)):
        if index % 2:
            selector_list[-1] += token
            continue
        for char in token:
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
            if char == "," and depth == 0:
                selector_list.append("")
            else:
                selector_list[-1] += char
    if any(not _js_trim(selector) for selector in selector_list):
        raise _RefusalError("an empty CSS selector")


def _check_stylesheet(css: str, references: set[str]) -> None:
    """Refuse a `<style>` element's text unless it holds only style rules and
    `@media`, `@supports` and `@keyframes` blocks, with no string across a line."""
    text = _check_css(css, references)
    stack: list[str] = []
    prelude = ""
    index = 0
    while index < len(text):
        char = text[index]
        level = stack[-1] if stack else "rules"
        if char in "\"'":
            end = text.find(char, index + 1)
            if end == -1:
                raise _RefusalError("an unclosed CSS string")
            string = text[index : end + 1]
            if re.search(r"[\r\n\f]", string):
                raise _RefusalError("a line break inside a CSS string")
            if level != "declarations":
                prelude += string
            index = end + 1
            continue
        index += 1
        if level == "declarations":
            if char == "{":
                raise _RefusalError("a nested CSS rule")
            if char == "}":
                stack.pop()
            continue
        if char == ";":
            raise _RefusalError("a CSS statement outside a rule")
        if char == "}":
            if _js_trim(prelude) or not stack:
                raise _RefusalError("an unbalanced CSS block")
            prelude = ""
            stack.pop()
            continue
        if char != "{":
            prelude += char
            continue
        at_rule = _AT_RULE_RE.match(prelude)
        if at_rule is not None:
            kind = _AT_RULES.get(at_rule.group(1).lower()) if level == "rules" else None
            if kind is None:
                raise _RefusalError(f"the CSS at-rule @{at_rule.group(1).lower()}")
            stack.append(kind)
        else:
            if level == "rules":
                _check_selectors(prelude)
            stack.append("declarations")
        prelude = ""
    if stack or _js_trim(prelude):
        raise _RefusalError("an unbalanced CSS block")
