"""``python -m hif_documents import-seia [--root data/seia] [--expediente N ...]`` and ``... parse``.

``import-seia`` uploads ``data/seia``'s files to the object store the environment names (``OBJECT_STORE_KIND``,
``S3_*``) and records their blobs in the database (``DB_*``). ``parse`` queues every parseable blob for
docparse's current engine (``DOCPARSE_URL``), then parses until the queue is empty or docparse is busy.
"""

import argparse
import sys
from pathlib import Path

from hif_db.service import get_database_service
from hif_documents.docparse import HttpDocparse
from hif_documents.parse_worker import ParseWorker
from hif_documents.seia_import import import_seia
from hif_documents.settings import object_store_from_settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m hif_documents")
    commands = parser.add_subparsers(dest="command", required=True)
    seia = commands.add_parser("import-seia", help="upload data/seia's files and record their blobs")
    seia.add_argument("--root", type=Path, default=Path("data/seia"))
    seia.add_argument(
        "--expediente",
        action="append",
        default=[],
        help="only this expediente (repeatable)",
    )
    commands.add_parser("parse", help="parse every stored blob with docparse; store pages and chunks")
    args = parser.parse_args(argv)
    if args.command == "parse":
        return _parse()

    report = import_seia(args.root, object_store_from_settings(), get_database_service(), args.expediente)
    sys.stdout.write(report.summary() + "\n")
    for path in report.missing:
        sys.stderr.write(f"missing: {path}\n")
    for path in report.mismatched:
        sys.stderr.write(f"size or sha256 differs from the index: {path}\n")
    for path in report.unfetched_lfs:
        sys.stderr.write(f"still a Git LFS pointer (run git lfs pull in the data repo): {path}\n")
    return 1 if report.mismatched or report.unfetched_lfs else 0


def _parse() -> int:
    docparse = HttpDocparse.from_settings()
    if not docparse.ready():
        sys.stderr.write("docparse is not ready (GET /ready); try again once its models are warm\n")
        return 1
    worker = ParseWorker(get_database_service(), object_store_from_settings(), docparse)
    queued = worker.queue_current_engine()
    counts: dict[str, int] = {}
    for outcome in worker.run_until_empty():
        counts[outcome.status] = counts.get(outcome.status, 0) + 1
    summary = ", ".join(f"{status} {n}" for status, n in sorted(counts.items())) or "nothing to parse"
    sys.stdout.write(f"queued {queued}; {summary}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
