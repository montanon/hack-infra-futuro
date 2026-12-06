"""Replay the four real benchmark cases through the SEIA kernel and report where it rejects them.

    uv run python -m scripts.seia_replay.replay [--data PATH] [expediente ...]

`--data` is the private seia-benchmark-data checkout (default `data/seia`, or `$SEIA_DATA`). A
rejected step leaves the case where it was and the replay goes on, so one gap does not hide the
rest. The report prints document types and expediente ids only: both are public on e-SEIA.
"""

import argparse
import os
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from platform_api.services.seia_fsm_gen import Rejection, State, Transition, step
from scripts.seia_replay.doc_types import NotModelled, Skip, classify
from scripts.seia_replay.manifest import Doc, read_case

ROOT = Path(__file__).resolve().parents[2]

CASES: dict[str, tuple[str, str]] = {
    "2143763121": ("Cerrillos Data Center", "dia"),
    "2161802015": ("Datacenter ST5", "dia"),
    "2152236746": ("Data Center EDCSCL11", "dia"),
    "2160211381": ("Línea HVDC Kimal - Lo Aguirre", "eia"),
}


@dataclass(frozen=True)
class StepRejected:
    step: int  # 1-based position in the case's dated record
    date: str
    doc_type: str
    reason: str
    legal_source: str | None


@dataclass
class CaseReport:
    expediente: str
    documents: int = 0
    accepted: int = 0
    skipped: int = 0
    final_state: State = State.TO_BE_FILED
    rejections: list[StepRejected] = field(default_factory=list)
    inferred: Counter[str] = field(default_factory=Counter)
    path: list[str] = field(default_factory=list)  # states entered, in order


def replay(expediente: str, docs: list[Doc], kind: str) -> CaseReport:
    """Fire each document's event in date order, from a case about to be filed.

    A document's asserted facts hold for its own step only. Participation (PAC, PCPI) is open from
    the document that opens it to the one that closes it, as the record shows, even when the kernel
    rejected either: the guard `participation_closed` then reflects the record, not a gap.
    """
    report = CaseReport(expediente, documents=len(docs))
    state = State.TO_BE_FILED
    base = frozenset({"is_dia" if kind == "dia" else "is_eia"})
    open_participation: Counter[str] = Counter()
    for n, doc in enumerate(docs, start=1):
        mapping = classify(doc, kind)
        if isinstance(mapping, Skip):
            report.skipped += 1
            continue
        if isinstance(mapping, NotModelled):
            report.rejections.append(StepRejected(n, f"{doc.date:%Y-%m-%d}", doc.doc_type, mapping.why, None))
            continue
        if mapping.closes and not open_participation[mapping.closes]:
            reason = f"closes a {mapping.closes} that is not open (never opened, or already closed)"
            report.rejections.append(StepRejected(n, f"{doc.date:%Y-%m-%d}", doc.doc_type, reason, None))
            continue
        if mapping.closes:
            open_participation[mapping.closes] -= 1  # a closing document closes before its guard is checked
        closed = {"participation_closed"} if not +open_participation else set()
        facts = frozenset(base | mapping.asserts | closed)
        if mapping.opens:
            open_participation[mapping.opens] += 1
        results = [step(state, event, mapping.actor, facts) for event in mapping.events]
        accepted = next((r for r in results if isinstance(r, Transition)), None)
        if accepted is None:
            refused = [r for r in results if isinstance(r, Rejection)]
            reason = " / ".join(r.reason for r in refused)
            source = next((r.legal_source for r in refused if r.legal_source), None)
            report.rejections.append(StepRejected(n, f"{doc.date:%Y-%m-%d}", doc.doc_type, reason, source))
            continue
        report.accepted += 1
        if accepted.inferred:
            report.inferred[f"{accepted.source.value} --{accepted.event.value}--> {accepted.target.value}"] += 1
        if accepted.target is not state:
            report.path.append(accepted.target.value)
        state = accepted.target
    report.final_state = state
    return report


def format_report(report: CaseReport, name: str = "") -> str:
    lines = [f"## {report.expediente} {name}".rstrip()]
    lines.append(
        f"{report.documents} documents: {report.accepted} accepted, {len(report.rejections)} rejected, "
        f"{report.skipped} skipped"
    )
    lines.append(f"final state: {report.final_state.value}")
    lines.append("path: " + " > ".join(report.path) if report.path else "path: (none)")
    if report.rejections:
        r = report.rejections[0]
        lines.append(
            f"first rejection: step {r.step} ({r.date}) {r.doc_type!r}: {r.reason} [{r.legal_source or 'no rule'}]"
        )
        grouped = Counter((r.doc_type, r.reason) for r in report.rejections)
        lines.append("all rejections, by document type and reason:")
        lines += [f"  {n} x {doc_type!r}: {reason}" for (doc_type, reason), n in grouped.most_common()]
    else:
        lines.append("first rejection: none")
    lines.append("inferred rows used: " + (", ".join(f"{k} ({n})" for k, n in report.inferred.items()) or "none"))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Replay the real benchmark cases through the SEIA kernel.")
    parser.add_argument("--data", type=Path, default=Path(os.environ.get("SEIA_DATA", ROOT / "data" / "seia")))
    parser.add_argument("expedientes", nargs="*", default=list(CASES))
    args = parser.parse_args(argv)
    unknown = [e for e in args.expedientes if e not in CASES]
    if unknown:
        parser.error(f"unknown expediente(s) {', '.join(unknown)}; known: {', '.join(CASES)}")
    if not (args.data / "manifests").is_dir():
        print(f"no manifests under {args.data}: check out the private data/seia submodule", file=sys.stderr)
        return 2
    for expediente in args.expedientes:
        name, kind = CASES[expediente]
        print(format_report(replay(expediente, read_case(args.data, expediente), kind), name) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
