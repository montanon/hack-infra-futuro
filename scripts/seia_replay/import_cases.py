"""Give every SEIA expediente whose snapshot status is a kernel end state a case at that state.

    uv run python -m scripts.seia_replay.import_cases [--batch N]

The case is imported, not replayed: ``cases.open_case`` opens it at the state the snapshot gives,
behind a seq-1 ``assumption`` row that says so (``SEIA snapshot 2026-12-02: ESTADO_EVALUACION=...``),
with no kernel step. The status is the expediente's ``listing_status``, which the snapshot import
(``make import-seed``) stores as ``ESTADO_EVALUACION`` verbatim.

Statuses with no kernel end state (in evaluation, not qualified, abandoned, an RCA renounced) get no
case: they are counted as "status only", and the API shows the status text on the expediente
(``ExpedienteOut.listing_status``). An expediente that already has a case is skipped, so a re-run
imports nothing new, and the benchmark cases a demo seed replays from their real record
(``replay.CASES``: Kimal - Lo Aguirre, Cerrillos, ST5, EDCSCL11) are never imported. Each batch is one transaction: a failure keeps the batches before it.
"""

import argparse
import sys
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente, SeiaCase
from hif_db.service import DatabaseService
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm
from scripts.seia_replay.replay import CASES

SNAPSHOT = "2026-12-02"  # retrieval date of data/seed/seia/proyectos_seia.csv (docs/data/seia-seed.md)
MODE = "replay"
BATCH = 1000  # expedientes per transaction: ~30 on the full snapshot (about 30,000 rows)
END_STATES: Mapping[str, fsm.State] = {
    "Aprobado": fsm.State.RCA_FAVOURABLE,
    "Desistido": fsm.State.WITHDRAWN,
    "No Admitido a Tramitación": fsm.State.INADMISSIBLE,
    "Rechazado": fsm.State.RCA_UNFAVOURABLE,
    "Caducado": fsm.State.RCA_LAPSED,
    "Revocado": fsm.State.RCA_REVOKED,
}
INSTRUMENT_FACTS: Mapping[str, str] = {"DIA": "is_dia", "EIA": "is_eia"}  # no instrument: no fact, never a guess
# The benchmark cases a demo seed replays from their real record (HIF-103, HIF-155): an imported
# case would block that replay (its first step is refused, and case_event is append-only).
RESERVED: frozenset[int] = frozenset(int(seia_id) for seia_id in CASES)


@dataclass
class ImportReport:
    imported: Counter[str] = field(default_factory=Counter)  # by snapshot status
    status_only: Counter[str] = field(default_factory=Counter)  # no kernel end state: no case
    had_case: int = 0
    reserved: int = 0


def assumption(seia_id: int, status: str) -> cases.Assumption:
    return cases.Assumption(
        reason=f"SEIA snapshot {SNAPSHOT}: ESTADO_EVALUACION={status}",
        idempotency_key=f"import:seia-snapshot:{SNAPSHOT}:{seia_id}",
    )


def import_batch(session: Session, after_id: int, size: int, report: ImportReport) -> int | None:
    """Import the next ``size`` SEIA expedientes with id above ``after_id``; the last id, or None at the end."""
    batch = session.scalars(
        select(Expediente)
        .where(col(Expediente.origin) == "seia", col(Expediente.id) > after_id)
        .order_by(col(Expediente.id))
        .limit(size)
    ).all()
    if not batch:
        return None
    ids = [e.id for e in batch]
    with_case = set(session.scalars(select(col(SeiaCase.expediente_id)).where(col(SeiaCase.expediente_id).in_(ids))))
    for expediente in batch:
        status = expediente.listing_status or ""
        state = END_STATES.get(status)
        if state is None:
            report.status_only[status or "(none)"] += 1
        elif expediente.seia_id in RESERVED:
            report.reserved += 1
        elif expediente.id in with_case:
            report.had_case += 1
        else:
            cases.open_case(
                session,
                mode=MODE,
                state=state,
                expediente_id=expediente.id,
                facts={fact} if (fact := INSTRUMENT_FACTS.get(expediente.instrument or "")) else set(),
                assumption=assumption(expediente.seia_id or 0, status),
            )
            report.imported[status] += 1
    return ids[-1]


def import_cases(db: DatabaseService, size: int = BATCH) -> ImportReport:
    report = ImportReport()
    last: int | None = 0
    while last is not None:
        with db.transaction() as session:
            last = import_batch(session, last, size, report)
    return report


def format_report(report: ImportReport) -> str:
    lines = [f"imported {sum(report.imported.values())} cases from the SEIA snapshot {SNAPSHOT}:"]
    lines += [f"  {n} x {status} -> {END_STATES[status].value}" for status, n in report.imported.most_common()]
    lines.append(f"already had a case: {report.had_case}; seeded from their real record: {report.reserved}")
    lines.append(f"status only (no case), {sum(report.status_only.values())}:")
    lines += [f"  {n} x {status}" for status, n in report.status_only.most_common()]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Open a case for every SEIA expediente in a kernel end state.")
    parser.add_argument("--batch", type=int, default=BATCH)
    args = parser.parse_args(argv)
    print(format_report(import_cases(DatabaseService(), args.batch)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
