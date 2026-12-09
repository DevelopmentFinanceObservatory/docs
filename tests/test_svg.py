"""Tests for `svg`, which decides which figure SVG files the build accepts."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dfo_docs.svg import svg_problem

# A verbatim copy of the website's src/lib/docs/test/fixtures/svg-cases.json.
_CASES = json.loads(
    (Path(__file__).parent / "fixtures" / "svg-cases.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("case", _CASES, ids=[case["name"] for case in _CASES])
def test_a_figure_file_is_accepted_or_refused_as_the_site_does(case):
    problem = svg_problem(case["svg"].encode())
    assert (problem is None) == (case["expect"] == "ok"), problem
