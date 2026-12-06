"""``python -m hif_docparse serve`` runs the HTTP service; ``python -m hif_docparse parse FILE`` prints one result.

``parse`` loads the engine in this process (no server, no child): for batch scripts and a quick look at a file.
"""

import argparse
import hashlib
import json
import logging
import shutil
import sys
import tempfile
import time
from pathlib import Path

import uvicorn

from hif_docparse.contract import PageOut, ParseResult, Source
from hif_docparse.engine import EngineError, ParseOptions, load_factory
from hif_docparse.settings import Settings
from hif_docparse.sniff import UnsupportedError, sniff_file


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="hif_docparse")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="run the HTTP service (settings from DOCPARSE_* variables)")
    one = commands.add_parser("parse", help="parse one file and print its ParseResult as JSON")
    one.add_argument("file", type=Path)
    one.add_argument("--max-pages", type=int, default=0, help="at most this many pages (default: the setting)")
    one.add_argument("--first-page", type=int, default=1)
    one.add_argument("--include-document", action="store_true")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = Settings()
    if args.command == "serve":
        uvicorn.run("hif_docparse.server:create_app", factory=True, host=settings.host, port=settings.port, workers=1)
        return 0
    options = ParseOptions(args.first_page, args.max_pages or settings.max_pages, args.include_document)
    return _parse_one(settings, args.file, options)


def _parse_one(settings: Settings, file: Path, options: ParseOptions) -> int:
    data = file.read_bytes()
    try:
        kind = sniff_file(file)
    except UnsupportedError as exc:
        sys.stderr.write(f"unsupported_format: {exc}\n")
        return 2
    engine = load_factory(settings.engine)(settings)
    sha256 = hashlib.sha256(data).hexdigest()
    with tempfile.TemporaryDirectory(prefix="docparse-") as tmp:
        path = Path(tmp) / f"{sha256}{kind.suffix}"  # the engine reads the suffix; the name is never logged
        shutil.copyfile(file, path)
        started = time.monotonic()
        try:
            out = engine.parse(path, options)
        except EngineError as exc:
            sys.stderr.write(f"{exc.kind}: {exc}\n")
            return 1
    result = ParseResult(
        source=Source(sha256=sha256, bytes=len(data), media_type=kind.media_type),
        engine=engine.fingerprint(),
        config_sha256=settings.config_sha256(),
        status=out["status"],
        paginated=out["paginated"],
        page_count=out["page_count"],
        truncated=out["truncated"],
        pages=[PageOut.model_validate(page) for page in out["pages"]],
        errors=out["errors"],
        duration_ms=round((time.monotonic() - started) * 1000),
        document=out.get("document"),
    )
    sys.stdout.write(json.dumps(result.model_dump(mode="json"), ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
