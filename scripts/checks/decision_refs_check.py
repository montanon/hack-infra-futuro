"""Every reference to a decision record points at an ADR that exists and still stands.

Cursor's swarms kept parallel agents consistent by making code hold build-checked references
to the design documents it depends on: when a decision changed, everything that cited it
broke and was updated. Here code, skills, rules and agent docs cite ADRs as ``ADR 0003`` or
``ADR-0003``; this check fails when that ADR does not exist or has been superseded, so the
person or agent who touches the code next sees which decision replaced it.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ADR_DIR = ROOT / "docs" / "adr"
REF = re.compile(r"\bADR[- ](\d{4})\b")
STATUS = re.compile(r"^- Status: (.+)$", re.MULTILINE)
SCANNED_DIRS = ("apps", "packages", "scripts", "tests", ".agents", "docs/field-guide")
SCANNED_FILES = ("AGENTS.md", "ONBOARDING.md", "README.md", "REVIEW.md", "CLAUDE.md")
SUFFIXES = {".py", ".ts", ".tsx", ".md", ".json", ".sh"}
SKIP_PARTS = {"node_modules", "__pycache__", ".venv", "dist"}


def adr_statuses(adr_dir: Path) -> dict[str, str]:
    statuses = {}
    for path in adr_dir.glob("[0-9][0-9][0-9][0-9]-*.md"):
        match = STATUS.search(path.read_text(encoding="utf-8"))
        statuses[path.name[:4]] = match.group(1).strip() if match else "Unknown"
    return statuses


def scanned(root: Path) -> list[Path]:
    files = [root / f for f in SCANNED_FILES if (root / f).is_file()]
    for d in SCANNED_DIRS:
        base = root / d
        if base.is_dir():
            files += [
                p
                for p in base.rglob("*")
                if p.is_file() and p.suffix in SUFFIXES and not SKIP_PARTS.intersection(p.parts)
            ]
    return sorted(set(files))


def check(root: Path = ROOT, adr_dir: Path = ADR_DIR) -> list[str]:
    statuses = adr_statuses(adr_dir)
    errors = []
    for path in scanned(root):
        text = path.read_text(encoding="utf-8", errors="replace")
        for n, line in enumerate(text.splitlines(), 1):
            for number in REF.findall(line):
                status = statuses.get(number)
                where = f"{path.relative_to(root)}:{n}"
                if status is None:
                    errors.append(f"{where}: ADR {number} does not exist in docs/adr/")
                elif status.startswith("Superseded"):
                    errors.append(f"{where}: ADR {number} is '{status}'; cite the ADR that replaced it")
    return errors


def main(root: Path = ROOT, adr_dir: Path = ADR_DIR) -> int:
    errors = check(root, adr_dir)
    for e in errors:
        print(f"decision-refs: {e}")
    if not errors:
        print("decision-refs: every ADR reference resolves")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
