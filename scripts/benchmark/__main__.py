"""uv run python -m scripts.benchmark findings.json [--gold path/to/gold.csv]"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from scripts.benchmark.findings import FindingsFormatError, load_findings
from scripts.benchmark.gold import GOLD_ST5_ICSARA1, GoldFormatError, load_gold
from scripts.benchmark.score import format_report, score


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m scripts.benchmark", description=__doc__)
    parser.add_argument("findings", type=Path, help="the checker's findings JSON")
    parser.add_argument("--gold", type=Path, default=GOLD_ST5_ICSARA1, help="gold CSV (default: ST5 round 1)")
    args = parser.parse_args(argv)
    try:
        findings = load_findings(args.findings)
    except (FindingsFormatError, OSError) as exc:
        print(f"{args.findings}: {exc}", file=sys.stderr)
        return 2
    try:
        gold = load_gold(args.gold)
    except (GoldFormatError, OSError, UnicodeDecodeError) as exc:
        print(f"{args.gold}: {exc}", file=sys.stderr)
        return 2
    sys.stdout.write(format_report(score(gold, findings)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
