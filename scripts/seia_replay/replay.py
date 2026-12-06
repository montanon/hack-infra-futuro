"""Replay the four real benchmark cases through the SEIA kernel and report where it rejects them.

    uv run python -m scripts.seia_replay.replay [--data PATH] [expediente ...]

`--data` is the private seia-benchmark-data checkout (default: the `data/seia` submodule). A
rejected step leaves the case where it was and the replay goes on, so one gap does not hide the
rest. The report prints document types and expediente ids only: both are public on e-SEIA.
"""

import argparse
import sys
from collections import Counter
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from platform_api.services.seia_fsm_gen import Actor, Event, Rejection, State, Transition, step
from scripts.seia_replay.doc_types import ADMITS, NotModelled, Skip, Step, classify
from scripts.seia_replay.manifest import Doc, read_case

ROOT = Path(__file__).resolve().parents[2]


class Outcome(StrEnum):
    """What the case's RCA decided, read from its resuelvo; `unrecorded` stops a replay at the RCA."""

    FAVOURABLE = "favourable"
    UNFAVOURABLE = "unfavourable"
    UNRECORDED = "unrecorded"


QUALIFY: dict[Outcome, tuple[Event, ...]] = {
    Outcome.FAVOURABLE: (Event.QUALIFY_FAVOURABLY,),
    Outcome.UNFAVOURABLE: (Event.QUALIFY_UNFAVOURABLY,),
}


@dataclass(frozen=True)
class Case:
    name: str
    kind: str  # "dia" or "eia"
    rca: Outcome
    rca_source: str


CASES: dict[str, Case] = {
    "2143763121": Case(
        "Cerrillos Data Center", "dia", Outcome.FAVOURABLE, "RCA 127/2020, resuelvo: calificar favorablemente"
    ),
    "2161802015": Case(
        "Datacenter ST5", "dia", Outcome.FAVOURABLE, "RCA 202513001172, resuelvo: calificar favorablemente"
    ),
    "2152236746": Case("Data Center EDCSCL11", "dia", Outcome.UNRECORDED, "withdrawn before an RCA"),
    "2160211381": Case(
        "Línea HVDC Kimal - Lo Aguirre",
        "eia",
        Outcome.FAVOURABLE,
        "RCA 20259900143, resuelvo: calificar favorablemente",
    ),
}


@dataclass(frozen=True)
class StepRejected:
    step: int  # 1-based position in the case's dated record
    date: str
    doc_type: str
    reason: str
    legal_source: str | None


@dataclass(frozen=True)
class AcceptedStep:
    """A step the kernel took, with what a writer needs to take it again on a stored case."""

    doc: Doc
    event: Event
    actor: Actor
    facts: frozenset[str]


@dataclass
class CaseReport:
    expediente: str
    documents: int = 0
    accepted: int = 0
    skipped: int = 0
    final_state: State = State.TO_BE_FILED
    rejections: list[StepRejected] = field(default_factory=list)
    inferred: Counter[str] = field(default_factory=Counter)
    asserted: Counter[str] = field(default_factory=Counter)  # guards a document asserted, not the kernel
    skips: Counter[str] = field(default_factory=Counter)  # by Skip.why
    path: list[str] = field(default_factory=list)  # states entered, in order
    steps: list[AcceptedStep] = field(default_factory=list)  # in the order taken


def _events(mapping: Step, rca: Outcome, expediente: str) -> tuple[Event, ...]:
    if not mapping.qualifies:
        return mapping.events
    if rca not in QUALIFY:
        raise ValueError(f"no recorded RCA outcome for {expediente}: read it from the RCA's resuelvo")
    return QUALIFY[rca]


def _record(report: CaseReport, accepted: Transition, asserts: frozenset[str], doc: Doc, facts: frozenset[str]) -> None:
    report.accepted += 1
    report.steps.append(AcceptedStep(doc, accepted.event, accepted.actor, facts))
    report.asserted.update(set(accepted.guards) & asserts)
    if accepted.inferred:
        report.inferred[f"{accepted.source.value} --{accepted.event.value}--> {accepted.target.value}"] += 1
    if accepted.target is not accepted.source:
        report.path.append(accepted.target.value)


def replay(expediente: str, docs: list[Doc], kind: str, rca: Outcome = Outcome.UNRECORDED) -> CaseReport:
    """Fire each document's event in date order, from a case about to be filed.

    A document's asserted facts hold for its own step only. Participation (PAC, PCPI) is open from
    the document that opens it to the one that closes it, as the record shows, even when the kernel
    rejected either: the guard `participation_closed` then reflects the record, not a gap.
    The live app derives the same guard from the case's steps instead
    (`platform_api.services.cases.participation_closed`); the seed's `apply_event` re-derives it, so a
    record whose participation documents disagree with its steps is refused there, not here.
    """
    report = CaseReport(expediente, documents=len(docs))
    state = State.TO_BE_FILED
    base = frozenset({"is_dia" if kind == "dia" else "is_eia"})
    open_participation: Counter[str] = Counter()
    pac_started = False
    admitted = {(d.part, d.group) for d in docs if d.part == "recursos" and ADMITS.match(d.doc_type)}
    for n, doc in enumerate(docs, start=1):
        mapping = classify(doc, kind)
        if isinstance(mapping, Skip):
            report.skipped += 1
            report.skips[mapping.why] += 1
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
        asserts = mapping.asserts | (mapping.if_admitted if (doc.part, doc.group) in admitted else frozenset())
        # close_pac needs an open PAC; the check above refused a close of a PAC that is not open.
        pac_open = {"pac_open"} if mapping.closes == "pac" else set()
        pcpi_open = {"pcpi_open"} if mapping.closes == "pcpi" else set()
        # open_pac needs a PAC not opened nor closed before: the record's first PAC opening.
        pac_unopened = {"pac_unopened"} if mapping.opens == "pac" and not pac_started else set()
        facts = frozenset(base | asserts | closed | pac_open | pcpi_open | pac_unopened)
        if "pac" in (mapping.opens, mapping.closes):
            pac_started = True
        if mapping.opens:
            open_participation[mapping.opens] += 1
        results = [step(state, event, mapping.actor, facts) for event in _events(mapping, rca, expediente)]
        accepted = next((r for r in results if isinstance(r, Transition)), None)
        if accepted is None:
            refused = [r for r in results if isinstance(r, Rejection)]
            reason = " / ".join(r.reason for r in refused)
            source = next((r.legal_source for r in refused if r.legal_source), None)
            report.rejections.append(StepRejected(n, f"{doc.date:%Y-%m-%d}", doc.doc_type, reason, source))
            continue
        _record(report, accepted, asserts, doc, facts)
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
    lines.append(
        "guards a document asserted: " + (", ".join(f"{k} ({n})" for k, n in report.asserted.items()) or "none")
    )
    lines.append("skipped, by reason:")
    lines += [f"  {n} x {why}" for why, n in report.skips.most_common()]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Replay the real benchmark cases through the SEIA kernel.")
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "seia")
    parser.add_argument("expedientes", nargs="*", default=list(CASES))
    args = parser.parse_args(argv)
    unknown = [e for e in args.expedientes if e not in CASES]
    if unknown:
        parser.error(f"unknown expediente(s) {', '.join(unknown)}; known: {', '.join(CASES)}")
    if not (args.data / "manifests").is_dir():
        print(f"no manifests under {args.data}: check out the private data/seia submodule", file=sys.stderr)
        return 2
    for expediente in args.expedientes:
        case = CASES[expediente]
        try:
            docs = read_case(args.data, expediente)
        except FileNotFoundError as error:
            print(error, file=sys.stderr)
            return 2
        report = replay(expediente, docs, case.kind, case.rca)
        print(format_report(report, case.name) + f"\nRCA outcome: {case.rca.value} ({case.rca_source})\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
