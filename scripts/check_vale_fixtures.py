#!/usr/bin/env python3
"""Checks each Vale rule in styles/DFO against its passing and failing sample.

Every rule `styles/DFO/<Rule>.yml` has a folder `tests/fixtures/vale/<Rule>/` holding
`pass.md`, `fail.md` and `expected.txt`. `fail.md` has one line per token or pattern
of the rule, and `expected.txt` lists the strings Vale should match there, one per
line. The check fails when a file is missing, when a sample folder names no rule,
when the set of strings the rule matches in `fail.md` differs from `expected.txt`
(so a token dropped from the rule fails it), or when `pass.md` raises an alert from
its rule. Other rules may fire on either sample. Matches compare case-insensitively.

Usage, from the repository root, with `vale` on PATH:
    python scripts/check_vale_fixtures.py
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "styles" / "DFO"
FIXTURES = ROOT / "tests" / "fixtures" / "vale"


def main() -> int:
    """Run Vale on every sample and compare its alerts with the expected ones."""
    vale = shutil.which("vale")
    if vale is None:
        print("vale is not on PATH; install the version .vale.ini names.")
        return 2

    rules = sorted(path.stem for path in RULES.glob("*.yml"))
    folders = sorted(path.name for path in FIXTURES.iterdir() if path.is_dir())
    problems = [
        f"{FIXTURES.name}/{name}/ names no rule in styles/DFO"
        for name in folders
        if name not in rules
    ]

    samples: list[tuple[str, Path, bool]] = []
    expected: dict[str, set[str]] = {}
    for rule in rules:
        for name, should_fire in (("pass.md", False), ("fail.md", True)):
            sample = FIXTURES / rule / name
            if sample.is_file():
                samples.append((rule, sample, should_fire))
            else:
                problems.append(f"DFO.{rule} has no sample {sample.relative_to(ROOT)}")
        listing = FIXTURES / rule / "expected.txt"
        if listing.is_file():
            expected[rule] = {
                line.casefold()
                for line in listing.read_text(encoding="utf-8").splitlines()
                if line
            }
        else:
            problems.append(f"DFO.{rule} has no {listing.relative_to(ROOT)}")

    # Vale exits 1 when a sample raises an error-level alert, which the failing
    # samples do by design, so its exit code says nothing here; a failed run shows
    # as output that is not JSON.
    result = subprocess.run(
        [vale, "--output=JSON", *(str(s.relative_to(ROOT)) for _, s, _ in samples)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        alerts = json.loads(result.stdout)
    except json.JSONDecodeError:
        print(f"vale did not return JSON:\n{result.stdout}{result.stderr}")
        return 2

    for rule, sample, should_fire in samples:
        path = str(sample.relative_to(ROOT))
        matched = {
            a["Match"].casefold()
            for a in alerts.get(path, [])
            if a["Check"] == f"DFO.{rule}"
        }
        if not should_fire:
            if matched:
                problems.append(f"{path} should raise no alert from DFO.{rule}")
        elif rule in expected and matched != expected[rule]:
            missing = sorted(expected[rule] - matched)
            extra = sorted(matched - expected[rule])
            problems.append(
                f"{path} matches differ from expected.txt for DFO.{rule}: "
                f"missing {missing}, unexpected {extra}"
            )

    for problem in problems:
        print(problem)
    print(f"Checked {len(samples)} samples for {len(rules)} rules.")
    if not rules:
        print("No rules found in styles/DFO.")
        return 1
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
