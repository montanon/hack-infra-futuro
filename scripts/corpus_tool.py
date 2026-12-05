"""Scaffold and maintain the corpus skill (.agents/skills/corpus/) without hand-editing indexes.

    uv run python -m scripts.corpus_tool new-topic <topic> "<Title>" "<what it covers>"
    uv run python -m scripts.corpus_tool new-file <topic> <slug> "<Title>" "<what it answers>" \\
        --source <url-or-description> [--source ...] --confidence official|second-hand|unverified
    uv run python -m scripts.corpus_tool touch <topic>/<slug>.md [--source <url>]

``new-topic`` creates ``<topic>/README.md`` and adds a row to the Topics table in SKILL.md.
``new-file`` creates ``<topic>/<slug>.md`` with the four header lines and adds a row to the
first table in the topic's README.md, filling each column by its header (Confidence, the link
column, a description column). ``touch`` sets ``Last verified`` to today and can add a source.
Each command refuses to overwrite an existing file. Run ``make contracts`` afterwards.
"""

import argparse
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / ".agents" / "skills" / "corpus"
CONFIDENCE = ("official", "second-hand", "unverified")
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LINK_COLUMNS = {"read", "start at", "file", "link"}
HEADER_LINES = 4


class CorpusToolError(Exception):
    """A command that cannot be applied; the message says why."""


def _today() -> str:
    return datetime.now(UTC).date().isoformat()


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def add_table_row(text: str, values: dict[str, str], before: str | None = None) -> str:
    """Append a row to the first Markdown table in ``text``.

    ``values`` maps column roles to text: ``title`` (first column; ``question`` instead when the
    first column is headed "Question"), ``link`` (a Read/Start at column), ``confidence`` (a
    Confidence column) and ``description`` (every other column).
    With ``before``, the row goes above the first row whose first cell contains it.
    """
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.startswith("|")), None)
    if start is None or start + 1 >= len(lines) or not set(lines[start + 1]) <= set("|-: "):
        raise CorpusToolError("no Markdown table found")
    header = [h.lower() for h in _cells(lines[start])]
    row: list[str] = []
    for i, name in enumerate(header):
        if i == 0:
            row.append(values.get("question", values["title"]) if name == "question" else values["title"])
        elif name in LINK_COLUMNS:
            row.append(values["link"])
        elif name == "confidence":
            row.append(values.get("confidence", ""))
        else:
            row.append(values.get("description", ""))
    end = start + 2
    while end < len(lines) and lines[end].startswith("|"):
        end += 1
    insert = end
    if before:
        insert = next((i for i in range(start + 2, end) if before in _cells(lines[i])[0]), end)
    lines.insert(insert, "| " + " | ".join(row) + " |")
    return "\n".join(lines) + ("\n" if text.endswith("\n") else "")


def new_topic(corpus: Path, topic: str, title: str, covers: str) -> Path:
    if not SLUG.match(topic):
        raise CorpusToolError(f"topic '{topic}' must be kebab-case")
    readme = corpus / topic / "README.md"
    if readme.exists():
        raise CorpusToolError(f"{topic}/README.md already exists: extend it instead")
    readme.parent.mkdir(parents=True)
    readme.write_text(f"# {title}\n\n| Question | Read |\n|---|---|\n", encoding="utf-8")
    skill = corpus / "SKILL.md"
    link = f"[{topic}/README.md]({topic}/README.md)"
    updated = add_table_row(
        skill.read_text(encoding="utf-8"), {"title": title, "description": covers, "link": link}, before="Live sources"
    )
    skill.write_text(updated, encoding="utf-8")
    return readme


def new_file(
    corpus: Path, topic: str, slug: str, *, title: str, answers: str, sources: list[str], confidence: str
) -> Path:
    readme = corpus / topic / "README.md"
    if not readme.exists():
        raise CorpusToolError(f"topic '{topic}' does not exist: run new-topic first")
    if not SLUG.match(slug):
        raise CorpusToolError(f"slug '{slug}' must be kebab-case")
    if confidence not in CONFIDENCE:
        raise CorpusToolError(f"confidence must be one of {', '.join(CONFIDENCE)}")
    if not sources:
        raise CorpusToolError("at least one --source is required")
    path = corpus / topic / f"{slug}.md"
    if path.exists():
        raise CorpusToolError(f"{topic}/{slug}.md already exists: extend it instead")
    path.write_text(
        f"# {title}\n- Sources: {', '.join(sources)}\n- Last verified: {_today()}\n- Confidence: {confidence}\n\n"
        "<!-- Facts in your own words, each traceable to a source above. Mark gaps as **not in docs**. -->\n",
        encoding="utf-8",
    )
    values = {
        "title": title,
        "question": answers,
        "description": answers,
        "confidence": confidence,
        "link": f"[{slug}.md]({slug}.md)",
    }
    readme.write_text(add_table_row(readme.read_text(encoding="utf-8"), values), encoding="utf-8")
    return path


def touch(corpus: Path, rel: str, source: str | None = None) -> Path:
    path = corpus / rel
    if not path.is_file():
        raise CorpusToolError(f"{rel} does not exist")
    lines = path.read_text(encoding="utf-8").splitlines()
    if (
        len(lines) < HEADER_LINES
        or not lines[2].startswith("- Last verified: ")
        or not lines[1].startswith("- Sources: ")
    ):
        raise CorpusToolError(f"{rel} lacks the corpus header")
    lines[2] = f"- Last verified: {_today()}"
    if source and source not in lines[1]:
        lines[1] = f"{lines[1]}, {source}"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None, corpus: Path = CORPUS) -> int:
    parser = argparse.ArgumentParser(description="Scaffold the corpus skill.")
    sub = parser.add_subparsers(dest="command", required=True)
    t = sub.add_parser("new-topic")
    t.add_argument("topic")
    t.add_argument("title")
    t.add_argument("covers")
    f = sub.add_parser("new-file")
    f.add_argument("topic")
    f.add_argument("slug")
    f.add_argument("title")
    f.add_argument("answers")
    f.add_argument("--source", action="append", default=[])
    f.add_argument("--confidence", required=True, choices=CONFIDENCE)
    u = sub.add_parser("touch")
    u.add_argument("path")
    u.add_argument("--source")
    args = parser.parse_args(argv)
    try:
        if args.command == "new-topic":
            done = new_topic(corpus, args.topic, args.title, args.covers)
        elif args.command == "new-file":
            done = new_file(
                corpus,
                args.topic,
                args.slug,
                title=args.title,
                answers=args.answers,
                sources=args.source,
                confidence=args.confidence,
            )
        else:
            done = touch(corpus, args.path, args.source)
    except CorpusToolError as exc:
        print(f"corpus-tool: {exc}")
        return 1
    print(f"corpus-tool: wrote {done.relative_to(corpus).as_posix()}; now run `make contracts`")
    return 0


if __name__ == "__main__":
    sys.exit(main())
