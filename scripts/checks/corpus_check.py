"""Validate the corpus skill (.agents/skills/corpus/), which is built for progressive disclosure.

Layout::

    corpus/SKILL.md            the index: links every topic's README.md and every shared file
    corpus/<topic>/README.md   the topic index: links every file in its folder
    corpus/<topic>/<file>.md   facts
    corpus/shared/<file>.md    facts used across topics (no README: linked from SKILL.md)

Every fact file starts with::

    # Title
    - Sources: <where the facts come from>
    - Last verified: YYYY-MM-DD
    - Confidence: official | second-hand | unverified

Every relative link in an index must resolve. Files older than ``--max-age-days`` are
reported; with ``--strict`` they fail the check.
"""

import argparse
import re
import sys
from datetime import UTC, date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / ".agents" / "skills" / "corpus"
INDEX = "README.md"
SOURCES = re.compile(r"^- Sources: \S.+$")
VERIFIED = re.compile(r"^- Last verified: (\d{4}-\d{2}-\d{2})$")
CONFIDENCE = re.compile(r"^- Confidence: (official|second-hand|unverified)$")
LINK = re.compile(r"\]\((?!https?://|#|mailto:)([^)\s#]+)")


def check_fact_file(path: Path, corpus: Path, today: date, max_age: int) -> tuple[list[str], list[str]]:
    """Errors and warnings for one fact file's header."""
    rel = path.relative_to(corpus).as_posix()
    lines = [*path.read_text(encoding="utf-8").splitlines()[:4], "", "", "", ""][:4]
    errors: list[str] = []
    warnings: list[str] = []
    if not lines[0].startswith("# "):
        errors.append(f"{rel}: line 1 must be a '# Title'")
    if not SOURCES.match(lines[1]):
        errors.append(f"{rel}: line 2 must be '- Sources: ...'")
    verified = VERIFIED.match(lines[2])
    if not verified:
        errors.append(f"{rel}: line 3 must be '- Last verified: YYYY-MM-DD'")
    else:
        try:
            when = date.fromisoformat(verified.group(1))
        except ValueError:
            errors.append(f"{rel}: '{verified.group(1)}' is not a real date")
        else:
            if when > today:
                errors.append(f"{rel}: last verified {when} is in the future")
            elif (today - when).days > max_age:
                warnings.append(f"{rel}: last verified {when}, over {max_age} days ago")
    if not CONFIDENCE.match(lines[3]):
        errors.append(f"{rel}: line 4 must be '- Confidence: official|second-hand|unverified'")
    return errors, warnings


def links(index: Path) -> set[Path]:
    """The files an index links to, resolved."""
    return {(index.parent / target).resolve() for target in LINK.findall(index.read_text(encoding="utf-8"))}


def check_indexes(corpus: Path) -> list[str]:
    """Every file is reachable from SKILL.md through at most one topic index, and no link is dead."""
    skill = corpus / "SKILL.md"
    if not skill.exists():
        return ["SKILL.md is missing"]
    errors: list[str] = []
    indexes = [skill, *sorted(corpus.glob(f"*/{INDEX}"))]
    errors.extend(
        f"{index.relative_to(corpus).as_posix()}: link to missing {target.name}"
        for index in indexes
        for target in sorted(links(index))
        if not target.exists()
    )
    top = links(skill)
    for folder in sorted(p for p in corpus.iterdir() if p.is_dir()):
        readme = folder / INDEX
        if readme.exists():
            if readme.resolve() not in top:
                errors.append(f"SKILL.md does not link {folder.name}/{INDEX}")
            linked = links(readme)
            parent = readme
        else:
            linked, parent = top, skill
        errors.extend(
            f"{fact.relative_to(corpus).as_posix()} is not linked from {parent.relative_to(corpus).as_posix()}"
            for fact in sorted(folder.glob("*.md"))
            if fact.name != INDEX and fact.resolve() not in linked
        )
    return errors


def fact_files(corpus: Path) -> list[Path]:
    return sorted(p for p in corpus.glob("*/*.md") if p.name != INDEX)


def main(argv: list[str] | None = None, corpus: Path = CORPUS, today: date | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-age-days", type=int, default=14)
    parser.add_argument("--strict", action="store_true", help="fail on stale files too")
    args = parser.parse_args(argv)
    now = today or datetime.now(UTC).date()
    errors = check_indexes(corpus)
    warnings: list[str] = []
    files = fact_files(corpus)
    for path in files:
        e, w = check_fact_file(path, corpus, now, args.max_age_days)
        errors += e
        warnings += w
    for line in errors:
        print(f"corpus: {line}")
    for line in warnings:
        print(f"corpus: stale: {line}")
    if not errors:
        topics = len(list(corpus.glob(f"*/{INDEX}")))
        print(f"corpus: {topics} topics, {len(files)} fact files valid")
    return 1 if errors or (args.strict and warnings) else 0


if __name__ == "__main__":
    sys.exit(main())
