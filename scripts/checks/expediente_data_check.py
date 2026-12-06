"""The committed expediente artifacts match the code that writes them and the tests' contract.

Like ``check-map-data``, this fails when the artifacts under ``hif_similares/data`` drift from
the contract (hard rule 5). It needs no submodule: it reads the committed artifacts only, and
compares them against ``hif_similares.expediente``'s reader and ``hif_similares.actors``' privacy
rule, never against the private manifests.
"""

import json
import sys
from pathlib import Path
from typing import Any

import hif_similares
from hif_similares.actors import ORG_TOKENS, EmisorKind
from hif_similares.expediente import DATA_DIR as EXPEDIENTE_DATA_DIR
from hif_similares.expediente import Expediente, ExpedienteNotAvailableError, available_expedientes, load_expediente

ACTUACION_KEYS = {"row", "doc_type", "date", "folio", "numero_oficial", "emisor_kind", "agency", "hito"}
BENCHMARK_EXPEDIENTES = ("2143763121", "2152236746", "2161802015")


def _check_actuaciones(expediente_id: str, expediente: Expediente, raw: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    kinds = {kind.value for kind in EmisorKind}
    rows = [a.row for a in expediente.actuaciones]
    if not rows:
        errors.append(f"{expediente_id}: has no actuaciones")
    if rows != sorted(rows) or len(set(rows)) != len(rows):
        errors.append(f"{expediente_id}: actuacion rows are not sorted and unique")
    dates = [a.date for a in expediente.actuaciones if a.date is not None]
    if dates != sorted(dates):
        errors.append(f"{expediente_id}: actuacion dates are not non-decreasing")

    for actuacion in raw["actuaciones"]:
        if not set(actuacion) <= ACTUACION_KEYS:
            errors.append(f"{expediente_id}: actuacion has keys outside the contract: {set(actuacion)}")
        if actuacion["emisor_kind"] not in kinds:
            errors.append(f"{expediente_id}: unknown emisor_kind {actuacion['emisor_kind']!r}")
        if "destinatario" in actuacion:
            errors.append(f"{expediente_id}: actuacion carries a destinatario")
        agency = actuacion["agency"]
        if agency is not None and not any(token in agency for token in ORG_TOKENS):
            errors.append(f"{expediente_id}: agency {agency!r} does not contain an ORG_TOKENS token")
        if agency is not None and any(sep in agency for sep in (",", " - ", "\u2013", "|", ";")):
            errors.append(f"{expediente_id}: agency {agency!r} carries text beyond the organisation name")
    return errors


def _check_problems(expediente_id: str, expediente: Expediente) -> list[str]:
    errors: list[str] = []
    actuaciones_by_row = {a.row: a for a in expediente.actuaciones}
    for problem in expediente.problems:
        actuacion = actuaciones_by_row.get(problem.actuacion_row)
        if actuacion is None or "Informe consolidado" not in actuacion.doc_type:
            errors.append(
                f"{expediente_id}: problem {problem.id} does not cite an ICSARA actuación of its own expediente"
            )

    if expediente_id != "2161802015":
        if expediente.problems != ():
            errors.append(f"{expediente_id}: expected no mined problems")
        if expediente.problems_coverage.level != "none":
            errors.append(f"{expediente_id}: expected problems_coverage.level == 'none'")
        if not expediente.problems_coverage.not_mined_rows:
            errors.append(f"{expediente_id}: expected a non-empty not_mined_rows")
        if "ADR-0014" not in expediente.problems_coverage.note:
            errors.append(f"{expediente_id}: problems_coverage.note should cite ADR-0014")
    return errors


def check() -> list[str]:
    errors: list[str] = []
    data_dir = Path(hif_similares.__file__).resolve().parent / "data"
    if data_dir != EXPEDIENTE_DATA_DIR:
        errors.append(f"hif_similares.expediente.DATA_DIR ({EXPEDIENTE_DATA_DIR}) does not match {data_dir}")

    ids = available_expedientes()
    if ids != BENCHMARK_EXPEDIENTES:
        errors.append(f"available_expedientes() is {ids}, expected {BENCHMARK_EXPEDIENTES}")
        return errors

    for expediente_id in ids:
        try:
            expediente = load_expediente(expediente_id)
        except ExpedienteNotAvailableError as exc:
            errors.append(f"{expediente_id}: load_expediente raised {exc!r}")
            continue

        raw = json.loads((data_dir / "expedientes" / f"{expediente_id}.json").read_text(encoding="utf-8"))
        errors.extend(_check_actuaciones(expediente_id, expediente, raw))
        errors.extend(_check_problems(expediente_id, expediente))

    return errors


def main() -> int:
    errors = check()
    for e in errors:
        print(f"expediente-data: {e}")
    if not errors:
        print("expediente-data: ok")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
