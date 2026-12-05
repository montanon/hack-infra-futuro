"""Validate the ADRs in docs/adr/ and keep the index in docs/adr/README.md in step.

Every ADR is ``docs/adr/NNNN-kebab-slug.md`` and starts with::

    # NNNN. Title
    - Status: Proposed | Accepted | Rejected | Deprecated | Superseded by NNNN
    - Date: YYYY-MM-DD

``--write`` regenerates the index between the markers; without it the script only checks.
"""

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ADR_DIR = ROOT / "docs" / "adr"
START, END = "<!-- adr-index:start -->", "<!-- adr-index:end -->"
FILENAME = re.compile(r"^(\d{4})-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
TITLE = re.compile(r"^# (\d{4})\. (.+)$")
STATUS = re.compile(r"^- Status: (Proposed|Accepted|Rejected|Deprecated|Superseded by (\d{4}))$")
DATE = re.compile(r"^- Date: \d{4}-\d{2}-\d{2}$")


@dataclass(frozen=True)
class Adr:
    number: str
    title: str
    status: str
    path: Path


def parse(path: Path) -> tuple[Adr | None, list[str]]:
    errors: list[str] = []
    name = FILENAME.match(path.name)
    if not name:
        return None, [f"{path.name}: name must be NNNN-kebab-slug.md"]
    lines = path.read_text(encoding="utf-8").splitlines()
    head = [*lines[:3], "", "", ""][:3]
    title, status, date = TITLE.match(head[0]), STATUS.match(head[1]), DATE.match(head[2])
    if not title:
        errors.append(f"{path.name}: line 1 must be '# {name.group(1)}. Title'")
    elif title.group(1) != name.group(1):
        errors.append(f"{path.name}: heading number {title.group(1)} does not match the file name")
    if not status:
        errors.append(
            f"{path.name}: line 2 must be '- Status: Proposed|Accepted|Rejected|Deprecated|Superseded by NNNN'"
        )
    if not date:
        errors.append(f"{path.name}: line 3 must be '- Date: YYYY-MM-DD'")
    if errors or title is None or status is None:
        return None, errors
    return Adr(name.group(1), title.group(2).strip(), status.group(1), path), []


def collect(adr_dir: Path) -> tuple[list[Adr], list[str]]:
    adrs: list[Adr] = []
    errors: list[str] = []
    for path in sorted(adr_dir.glob("*.md")):
        if path.name == "README.md" or path.name.startswith("template"):
            continue
        adr, errs = parse(path)
        errors += errs
        if adr:
            adrs.append(adr)
    numbers = [a.number for a in adrs]
    errors += [f"ADR number {n} is used twice" for n in sorted({n for n in numbers if numbers.count(n) > 1})]
    known = set(numbers)
    for a in adrs:
        target = re.search(r"\d{4}", a.status)
        if target and target.group(0) not in known:
            errors.append(f"{a.path.name}: superseded by {target.group(0)}, which does not exist")
    return adrs, errors


def render(adrs: list[Adr]) -> str:
    rows = [f"| [{a.number}]({a.path.name}) | {a.title} | {a.status} |" for a in adrs]
    return "\n".join([START, "| ADR | Title | Status |", "|---|---|---|", *rows, END])


def apply_index(readme: str, index: str) -> str:
    if START not in readme or END not in readme:
        raise ValueError("docs/adr/README.md lacks the adr-index markers")
    before, rest = readme.split(START, 1)
    _, after = rest.split(END, 1)
    return before + index + after


def main(argv: list[str] | None = None, adr_dir: Path = ADR_DIR) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="regenerate the index instead of checking it")
    args = parser.parse_args(argv)
    adrs, errors = collect(adr_dir)
    readme_path = adr_dir / "README.md"
    try:
        updated = apply_index(readme_path.read_text(encoding="utf-8"), render(adrs))
    except (OSError, ValueError) as exc:
        errors.append(str(exc))
        updated = None
    if updated is not None:
        if args.write:
            readme_path.write_text(updated, encoding="utf-8")
        elif updated != readme_path.read_text(encoding="utf-8"):
            errors.append("docs/adr/README.md index is stale: run `make adr-index`")
    for e in errors:
        print(f"adr: {e}")
    if not errors:
        print(f"adr: {len(adrs)} ADRs, index current")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
