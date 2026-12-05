"""Tests for scripts/check_home_text.py: which home strings Vale sees, and that a
banned word in one fails the check.
"""

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check_home_text.py"
# `vale sync` installs the Prose package that .vale.ini names into styles/.
STYLES = SCRIPT.parent.parent / "styles"

spec = importlib.util.spec_from_file_location("check_home_text", SCRIPT)
assert spec is not None and spec.loader is not None
check_home_text = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_home_text)

INDEX = """---
title: DFO docs
home:
  heading: What do you want to do?
  jobs:
    - name: Retrieve
      title: {title}
      lede: Search the data.
      pages:
        - use/download-a-dataset
  connect:
    text: Add the DFO.
    pages: [build/api]
---

# DFO docs
"""


def test_home_strings_skip_pages_and_name_fields(tmp_path: Path) -> None:
    page = tmp_path / "index.md"
    page.write_text(INDEX.format(title="Find data"), encoding="utf-8")

    strings = check_home_text.home_strings(check_home_text.read_front_matter(page))

    assert strings == [
        ("home.heading", "What do you want to do?"),
        ("home.jobs[0].name", "Retrieve"),
        ("home.jobs[0].title", "Find data"),
        ("home.jobs[0].lede", "Search the data."),
        ("home.connect.text", "Add the DFO."),
    ]


@pytest.mark.skipif(shutil.which("vale") is None, reason="vale is not on PATH")
@pytest.mark.skipif(
    not (STYLES / "DFO").is_dir()
    or not (STYLES / "config" / "vocabularies" / "ProseDFO").is_dir(),
    reason="the Prose package is not installed; run `vale sync`",
)
@pytest.mark.parametrize(
    ("title", "code", "field"),
    [("Find data", 0, None), ("Find figures", 1, "home.jobs[0].title")],
)
def test_script_fails_on_banned_word(
    tmp_path: Path, title: str, code: int, field: str | None
) -> None:
    page = tmp_path / "index.md"
    page.write_text(INDEX.format(title=title), encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(page)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == code, result.stdout
    if field:
        assert field in result.stdout
