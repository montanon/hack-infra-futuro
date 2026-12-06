"""Download Chile's open geodata into the private data submodule (HIF-2).

    uv run python -m scripts.geodata_download            # every source in the manifest
    uv run python -m scripts.geodata_download dga ine    # sources whose id starts with these
    uv run python -m scripts.geodata_download --out /tmp/geo minvu-prms

Rerunnable: files that already exist are skipped. Output: raw/<source>/ holds files as
published, layers/<source>/ holds GeoJSON in EPSG:4326, download.log the run's log. The
default folder is inside the private submodule `data/seia`: never commit the data to this
public repository. Licences and credit lines: `SOURCES.md` in the data folder.
"""

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from scripts.geodata.http import Fetcher
from scripts.geodata.manifest import DEFAULT_MANIFEST, load_manifest
from scripts.geodata.run import run, select

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "data" / "seia" / "geodata"


def _parse(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("prefixes", nargs="*", help="only sources whose id starts with one of these")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help=f"output folder (default: {DEFAULT_OUT})")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST, help="the list of sources")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None, fetcher: Fetcher | None = None) -> int:
    args = _parse(argv)
    sources = select(load_manifest(args.manifest), args.prefixes)
    if not sources:
        print(f"no source id starts with any of {args.prefixes}; see {args.manifest}")
        return 2
    args.out.mkdir(parents=True, exist_ok=True)
    package_logger = logging.getLogger("scripts.geodata")
    handlers: list[logging.Handler] = [
        logging.StreamHandler(sys.stderr),
        logging.FileHandler(args.out / "download.log", encoding="utf-8"),
    ]
    for handler in handlers:
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%H:%M:%S"))
        package_logger.addHandler(handler)
    previous_level = package_logger.level
    package_logger.setLevel(logging.INFO)
    try:
        failures = run(fetcher or Fetcher(), sources, args.out)
    finally:
        package_logger.setLevel(previous_level)
        for handler in handlers:
            package_logger.removeHandler(handler)
            handler.close()
    if failures:
        print(f"{len(failures)} source(s) failed:")
        for line in failures:
            print(f"  - {line}")
        return 1
    print("done: every selected source is present")
    return 0


if __name__ == "__main__":
    sys.exit(main())
