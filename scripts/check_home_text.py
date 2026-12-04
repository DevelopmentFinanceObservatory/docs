#!/usr/bin/env python3
"""Runs Vale on the text of the `home` block in `content/hub/index.md`.

Vale checks top-level front matter strings such as `title` and `description`, and
skips values nested in a mapping, so the job titles, ledes, and connect text of the
home page reach no rule. This script collects every string under `home` except the
entries of `pages` lists (those are paths), writes each as its own paragraph into a
Markdown file inside a temporary directory laid out so the `[content/hub/**/*.md]`
section of `.vale.ini` applies, runs Vale on it, and prints each alert with the
front matter field it came from, such as `home.jobs[0].title`. The exit code is 1
when Vale raises an error-level alert, 2 when the run itself fails.

Usage, from the repository root, with `vale` on PATH:
    python scripts/check_home_text.py [path/to/index.md]
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "content" / "hub" / "index.md"
TEXT_FILE = Path("content") / "hub" / "home-text.md"


def read_front_matter(path: Path) -> dict[str, object]:
    """Return the YAML front matter of a Markdown file."""
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError(f"{path} has no front matter")
    _, _, rest = text.partition("---\n")
    block, found, _ = rest.partition("\n---")
    if not found:
        raise ValueError(f"{path} front matter is not closed")
    data = yaml.safe_load(block)
    if not isinstance(data, dict):
        raise ValueError(f"{path} front matter is not a mapping")
    return data


def home_strings(front_matter: dict[str, object]) -> list[tuple[str, str]]:
    """Return `(field, text)` for every string under `home`, skipping `pages` lists."""
    found: list[tuple[str, str]] = []

    def walk(value: object, field: str) -> None:
        if isinstance(value, str):
            found.append((field, value))
        elif isinstance(value, dict):
            for key, child in value.items():
                if key != "pages":
                    walk(child, f"{field}.{key}")
        elif isinstance(value, list):
            for index, child in enumerate(value):
                walk(child, f"{field}[{index}]")

    walk(front_matter.get("home"), "home")
    return found


def main() -> int:
    """Run Vale on the home text and report each alert with its field."""
    vale = shutil.which("vale")
    if vale is None:
        print("vale is not on PATH; install the version .vale.ini names.")
        return 2

    index = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else INDEX
    strings = home_strings(read_front_matter(index))
    if not strings:
        print(f"{index} has no home text to check.")
        return 0

    # Each string is one paragraph, so a Vale alert's line maps back to its field.
    lines: dict[int, str] = {}
    paragraphs: list[str] = []
    line = 1
    for field, text in strings:
        lines[line] = field
        paragraphs.append(" ".join(text.split()))
        line += 2

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copy(ROOT / ".vale.ini", work / ".vale.ini")
        (work / "styles").symlink_to(ROOT / "styles", target_is_directory=True)
        target = work / TEXT_FILE
        target.parent.mkdir(parents=True)
        target.write_text("\n\n".join(paragraphs) + "\n", encoding="utf-8")

        # Vale exits 1 on an error-level alert, so its exit code is read from the
        # JSON below; a failed run shows as output that is not JSON.
        result = subprocess.run(
            [vale, "--output=JSON", str(TEXT_FILE)],
            cwd=work,
            capture_output=True,
            text=True,
            check=False,
        )
    try:
        alerts = json.loads(result.stdout)
    except json.JSONDecodeError:
        print(f"vale did not return JSON:\n{result.stdout}{result.stderr}")
        return 2

    errors = 0
    for alert in alerts.get(str(TEXT_FILE), []):
        field = lines.get(alert["Line"], f"line {alert['Line']}")
        print(
            f"{field}: {alert['Severity']} {alert['Check']}: "
            f"{alert['Message']} ({alert['Match']})"
        )
        errors += alert["Severity"] == "error"
    print(f"Checked {len(strings)} home strings in {index.name}: {errors} errors.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
