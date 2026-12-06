"""Mine ICSARA/oficio PDFs of the private SEIA corpus into problems artifacts (HIF-85).

Run as a module: ``uv run python -m scripts.mine_icsaras``.

Offline, batch only (ADR-0025): never imported by runtime code. Reads the private data
repo named by ``SEIA_DATA_DIR`` (default ``data/seia``, ADR-0014), mines every expediente
with downloaded documents under ``docs/`` — not only ST5 — and writes
``problems/<id>.json`` payloads in the HIF-37 format.

The default output is ``<data-dir>/artifacts/problems/``, **not** the committed
``packages/similares/hif_similares/data/problems/``: mined artifacts are a review surface
and are committed only by human decision through ``make expediente-pack`` (ADR-0025).
``--gold`` validates the ST5 output against the public gold CSVs and prints coverage.

Options::

    --data-dir DIR     private data repo (default: SEIA_DATA_DIR or data/seia)
    --out DIR          output root for problems/ (default: <data-dir>/artifacts)
    --expediente ID    restrict to one or more expediente ids
    --gold             print the ST5 gold-coverage report after mining
"""

import argparse
import csv
import json
import os
import sys
from pathlib import Path

from scripts.icsara_miner.mine import compare_with_gold, mine_expediente

ROOT = Path(__file__).resolve().parents[1]
GOLD_DIR = ROOT / ".agents" / "skills" / "corpus" / "seia" / "gold"
ST5_ID = "2161802015"


def _resolve_data_dir(option: str | None) -> Path:
    if option is not None:
        return Path(option)
    return Path(os.environ.get("SEIA_DATA_DIR", str(ROOT / "data" / "seia")))


def _expedientes_with_docs(data_dir: Path) -> list[str]:
    docs_dir = data_dir / "docs"
    if not docs_dir.is_dir():
        return []
    return sorted(entry.name for entry in docs_dir.iterdir() if entry.is_dir() and (entry / "evaluacion").is_dir())


def _load_gold(name: str) -> list[dict[str, str]]:
    with (GOLD_DIR / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _print_gold_report(artifact: dict[str, object]) -> None:
    problems = artifact["problems"]
    if not isinstance(problems, list):
        raise TypeError("artifact['problems'] must be a list")
    for round_no, gold_name in ((1, "st5-icsara1.csv"), (2, "st5-icsara2.csv")):
        round_problems = [p for p in problems if p["round"] == round_no]
        report = compare_with_gold(round_problems, _load_gold(gold_name))
        outcomes = report["outcome_agreement"]
        themes = report["theme_agreement"]
        outcome_hits = sum(1 for value in outcomes.values() if value)
        theme_hits = sum(1 for value in themes.values() if value)
        print(
            f"gold round {round_no}: reproduced {report['reproduced']}/{report['gold_total']}, "
            f"extra mined rows {len(report['extra'])}, outcome agreement {outcome_hits}/{len(outcomes)}, "
            f"theme agreement {theme_hits}/{len(themes)}"
        )
        if report["missing"]:
            print(f"  missing gold ids: {', '.join(report['missing'])}")
        if report["extra"]:
            print(f"  extra mined ids: {', '.join(report['extra'])}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline ICSARA miner (HIF-85)")
    parser.add_argument("--data-dir", default=None)
    parser.add_argument("--out", default=None)
    parser.add_argument("--expediente", action="append", default=None)
    parser.add_argument("--gold", action="store_true")
    args = parser.parse_args(argv)

    data_dir = _resolve_data_dir(args.data_dir)
    if not (data_dir / "manifests").is_dir() or not (data_dir / "docs").is_dir():
        print(f"icsara-miner: no manifests/docs under {data_dir}; nothing written (ADR-0014)")
        return 0

    expedientes = args.expediente or _expedientes_with_docs(data_dir)
    out_dir = Path(args.out) if args.out else data_dir / "artifacts"
    problems_dir = out_dir / "problems"
    problems_dir.mkdir(parents=True, exist_ok=True)

    artifacts: dict[str, dict[str, object]] = {}
    for expediente_id in expedientes:
        if not (data_dir / "manifests" / f"{expediente_id}.txt").is_file():
            print(f"icsara-miner: {expediente_id}: no manifest; skipped")
            continue
        artifact = mine_expediente(data_dir, expediente_id)
        artifacts[expediente_id] = artifact
        (problems_dir / f"{expediente_id}.json").write_text(
            json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        coverage = artifact["problems_coverage"]
        print(
            f"icsara-miner: {expediente_id}: {len(artifact['problems'])} problems, "
            f"mined rows {coverage['mined_rows']}, not mined {coverage['not_mined_rows']} "
            f"({coverage['unmined_reasons']}), unattributed {coverage['unattributed']}"
        )

    print(f"icsara-miner: wrote {len(artifacts)} artifacts under {problems_dir}")

    if args.gold:
        if ST5_ID not in artifacts:
            print(f"icsara-miner: --gold needs ST5 ({ST5_ID}) among the mined expedientes")
            return 1
        _print_gold_report(artifacts[ST5_ID])
    return 0


if __name__ == "__main__":
    sys.exit(main())
