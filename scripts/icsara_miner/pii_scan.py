"""PII scan of mined problems artifacts before any of them is committed (HIF-129).

Run as a module: ``uv run python -m scripts.icsara_miner.pii_scan <artifact.json> [...]``.

The miner's declared limitation (``problems_coverage.note``, HIF-85) is that summaries strip
e-mail addresses but not person names appearing mid-sentence. ADR-0025 makes committing a
mined artifact a human decision; this scan is the mechanical part of that review. It scans
the ``summary`` and ``agency`` strings of every problem for three person-name patterns:

- ``honorific``: a capitalized multiword sequence preceded by don/doña/sr./sra./señor(a).
- ``role``: a capitalized multiword sequence right after ``Evaluador(a)`` or ``Observante``.
- ``capitalized_sequence``: any other capitalized multiword sequence left once spans
  carrying an organisation token (``hif_similares.actors.ORG_TOKENS``) or a company suffix
  are excluded. This detector is noisy by nature — place and project names fire too — so
  every finding is reported for triage, never silently dropped.

Output is masked (``F*** N*** I***``): the report may end up in a public PR, so full names
never reach stdout or logs. There is deliberately no ``--reveal`` flag; triage reads the
private artifact itself. ``redact_names`` replaces high-confidence (honorific/role) name
spans with ``[nombre]`` and is the only sanctioned redaction pass.

Exit code: 1 when any artifact carries a finding, 0 when all are clean.
"""

import argparse
import json
import re
import sys
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hif_similares.actors import ORG_TOKENS

REDACTED = "[nombre]"

# Company suffixes mirror hif_similares.actors' private list; they mark a legal entity,
# never a person, so sequences carrying one are not findings.
_COMPANY_SUFFIXES: tuple[str, ...] = ("SpA", "S.A.", "S.A", "LTDA", "Ltda", "EIRL", "E.I.R.L.", "Limitada")

# A capitalized word in mixed case; all-caps words are accepted only in the high-precision
# contexts (after an honorific or a role), otherwise shouty headings would flood the scan.
_MIXED = r"[A-ZÁÉÍÓÚÑÜ][a-záéíóúñü]+"
_SHOUT = r"[A-ZÁÉÍÓÚÑÜ]{2,}"
_CONNECTOR = r"(?:de|del|la|las|los|y)"
_CONNECTORS = frozenset(("de", "del", "la", "las", "los", "y"))

_NAME_WORD = rf"(?:{_MIXED}|{_SHOUT})"
# First word plus 1-3 more, each optionally joined by a lowercase connector ("de", "la").
_NAME = rf"{_NAME_WORD}(?:\s+(?:{_CONNECTOR}\s+)?{_NAME_WORD}){{1,3}}"
_MIXED_NAME = rf"{_MIXED}(?:\s+(?:{_CONNECTOR}\s+)?{_MIXED}){{1,4}}"

_HONORIFIC_RE = re.compile(rf"(?i:don|doña|sr\.?|sra\.?|sres\.?|señor(?:a|es)?)\s+({_NAME})")
_ROLE_RE = re.compile(rf"(?i:\bevaluador(?:a|es)?|\bobservante(?:s)?)\s*[:;,]?\s+({_NAME})")
_SEQUENCE_RE = re.compile(rf"\b{_MIXED_NAME}")

HIGH_CONFIDENCE_KINDS = frozenset(("honorific", "role"))


@dataclass(frozen=True)
class NameFinding:
    """One person-name-shaped span in a text; the name itself is stored only masked."""

    kind: str  # "honorific" | "role" | "capitalized_sequence"
    masked: str
    start: int
    end: int


@dataclass(frozen=True)
class ArtifactFinding:
    """A name finding located in one problem of one artifact."""

    problem_id: str
    field: str  # "summary" | "agency"
    kind: str
    masked: str


def mask_name(name: str) -> str:
    """Initials-only form of a name: ``Fabricio Nombre Inventado`` → ``F*** N*** I***``."""
    parts = []
    for word in name.split():
        if word.lower() in _CONNECTORS:
            parts.append(word.lower())
        else:
            parts.append(word[0] + "***")
    return " ".join(parts)


def _is_org_or_company(sequence: str) -> bool:
    return any(token in sequence for token in ORG_TOKENS) or any(suffix in sequence for suffix in _COMPANY_SUFFIXES)


def scan_text(text: str) -> list[NameFinding]:
    """Person-name-shaped spans in ``text``, ordered; overlapping duplicates removed."""
    findings: list[NameFinding] = []
    for pattern, kind in ((_HONORIFIC_RE, "honorific"), (_ROLE_RE, "role")):
        findings.extend(
            NameFinding(kind, mask_name(match.group(1)), match.start(1), match.end(1))
            for match in pattern.finditer(text)
        )
    covered = [(finding.start, finding.end) for finding in findings]
    for match in _SEQUENCE_RE.finditer(text):
        sequence = match.group(0)
        if _is_org_or_company(sequence):
            continue
        if any(match.start() >= start and match.end() <= end for start, end in covered):
            continue
        findings.append(NameFinding("capitalized_sequence", mask_name(sequence), match.start(), match.end()))
    return sorted(findings, key=lambda finding: finding.start)


def scan_artifact(artifact: dict[str, Any]) -> list[ArtifactFinding]:
    """All findings in the ``summary`` and ``agency`` strings of an artifact's problems."""
    findings: list[ArtifactFinding] = []
    problems = artifact.get("problems", [])
    if not isinstance(problems, list):
        raise TypeError("artifact['problems'] must be a list")
    for problem in problems:
        problem_id = str(problem.get("id", "?"))
        for field in ("summary", "agency"):
            value = problem.get(field)
            if not isinstance(value, str) or not value:
                continue
            findings.extend(
                ArtifactFinding(problem_id, field, finding.kind, finding.masked) for finding in scan_text(value)
            )
    return findings


def redact_names(text: str, kinds: Collection[str] = HIGH_CONFIDENCE_KINDS) -> str:
    """Replace high-confidence person-name spans with ``[nombre]``; nothing else is touched.

    Only honorific/role findings are redacted: a bare capitalized sequence may be a place
    or project name, and redacting those would damage the data without protecting anyone.
    """
    findings = [finding for finding in scan_text(text) if finding.kind in kinds]
    for finding in sorted(findings, key=lambda f: f.start, reverse=True):
        text = text[: finding.start] + REDACTED + text[finding.end :]
    return text


def scan_file(path: Path) -> list[ArtifactFinding]:
    """Findings of one committed-format ``problems/<id>.json`` artifact."""
    artifact = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(artifact, dict):
        raise TypeError(f"{path} does not contain a JSON object")
    return scan_artifact(artifact)


def main(argv: Sequence[str] | None = None) -> int:
    """Scan each artifact file; print masked findings per expediente; 1 if any exist."""
    parser = argparse.ArgumentParser(description="PII scan of mined problems artifacts (HIF-129)")
    parser.add_argument("artifacts", nargs="+", help="problems/<id>.json files to scan")
    args = parser.parse_args(argv)

    clean = True
    for raw in args.artifacts:
        path = Path(raw)
        artifact = json.loads(path.read_text(encoding="utf-8"))
        problems = artifact.get("problems", [])
        findings = scan_artifact(artifact)
        print(f"pii-scan: {path.stem}: {len(findings)} findings in {len(problems)} problems")
        seen: set[tuple[str, str, str, str]] = set()
        for finding in findings:
            key = (finding.problem_id, finding.field, finding.kind, finding.masked)
            if key in seen:
                continue
            seen.add(key)
            print(f"  {finding.problem_id} {finding.field} {finding.kind} {finding.masked}")
        if findings:
            clean = False
    return 0 if clean else 1


if __name__ == "__main__":
    sys.exit(main())
