"""Run the manifest: each source on its own, so one broken server never stops the rest."""

import logging
import shutil
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path

from scripts.geodata import SOURCE_ERRORS
from scripts.geodata.arcgis import dump_layer, dump_service, exists, slug
from scripts.geodata.http import Fetcher
from scripts.geodata.ipt import download_index
from scripts.geodata.manifest import Source
from scripts.geodata.seia import download_projects
from scripts.geodata.wfs import dump_workspace

logger = logging.getLogger(__name__)

MIN_FILE_BYTES = 10_000  # smaller than this and it is an error page or a leftover


def download_file(fetch: Fetcher, url: str, out: Path) -> None:
    if exists(out, MIN_FILE_BYTES):
        logger.info("skip %s (exists)", out)
        return
    data = fetch.get(url, timeout=1200)
    if len(data) < MIN_FILE_BYTES and b"<html" in data[:500].lower():
        raise RuntimeError(f"got an HTML page of {len(data)} bytes, not the file")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    logger.info("ok   %s (%d MB)", out, len(data) >> 20)


def extract(archive: Path) -> None:
    target = archive.with_name("extracted")
    if not archive.exists() or target.exists():
        return
    bsdtar = shutil.which("bsdtar")
    if bsdtar is None:
        logger.warning("bsdtar not found: %s left packed", archive)
        return
    target.mkdir()
    subprocess.run([bsdtar, "-xf", str(archive), "-C", str(target)], check=True)
    logger.info("ok   extracted %s", archive)


def _file(fetch: Fetcher, source: Source, out: Path) -> list[str]:
    download_file(fetch, source.url, out / "raw" / source.dest)
    if source.extract:
        extract(out / "raw" / source.dest)
    return []


def _arcgis(fetch: Fetcher, source: Source, out: Path) -> list[str]:
    if source.layers is not None:
        return dump_service(fetch, source.url, out / "layers" / source.dest, source.layers)
    dump_layer(fetch, source.url, out / "layers" / source.dest / f"{slug(source.id)}.geojson")
    return []


def _wfs(fetch: Fetcher, source: Source, out: Path) -> list[str]:
    return dump_workspace(fetch, source.url, source.layers or ".*", out / "layers" / source.dest)


def _seia(fetch: Fetcher, source: Source, out: Path) -> list[str]:
    if exists(out / "layers" / "sea" / "seia_proyectos.geojson"):
        logger.info("skip %s (exists)", source.id)
    else:
        download_projects(fetch, out)
    return []


def _portal_ipt(fetch: Fetcher, source: Source, out: Path) -> list[str]:
    if exists(out / "raw" / source.dest):
        logger.info("skip %s (exists)", source.id)
        return []
    return download_index(fetch, source.url, out / "raw" / source.dest)


# Each returns what failed inside the source (a layer, an instrument type); raising fails it all.
RUNNERS: dict[str, Callable[[Fetcher, Source, Path], list[str]]] = {
    "file": _file,
    "arcgis": _arcgis,
    "wfs": _wfs,
    "seia": _seia,
    "portal-ipt": _portal_ipt,
}


def run(fetch: Fetcher, sources: Sequence[Source], out: Path, prefixes: Sequence[str] = ()) -> list[str]:
    """Download the sources whose id starts with one of `prefixes` (all when empty).

    Returns one line per failure, `<source id>: <what failed>`.
    """
    failures: list[str] = []
    for source in sources:
        if prefixes and not source.id.startswith(tuple(prefixes)):
            continue
        try:
            failures += [f"{source.id}: {problem}" for problem in RUNNERS[source.kind](fetch, source, out)]
        except (*SOURCE_ERRORS, subprocess.CalledProcessError) as error:
            failures.append(f"{source.id}: {error}")
            logger.warning("FAIL %s: %s", source.id, error)
    return failures
