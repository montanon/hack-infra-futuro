"""Run the manifest: each source on its own, so one broken server never stops the rest."""

import logging
import shutil
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path

from scripts.geodata import SOURCE_ERRORS
from scripts.geodata.arcgis import dump_layer, dump_service
from scripts.geodata.http import Fetcher
from scripts.geodata.ipt import download_index
from scripts.geodata.manifest import Source
from scripts.geodata.seia import download_projects
from scripts.geodata.store import exists, slug, write_atomic
from scripts.geodata.wfs import dump_workspace

logger = logging.getLogger(__name__)


def _is_html(data: bytes) -> bool:
    """A server's error or login page where a data file was expected, whatever its size."""
    return b"<html" in data[:500].lower()


def download_file(fetch: Fetcher, url: str, out: Path) -> None:
    if exists(out):
        logger.info("skip %s (exists)", out)
        return
    data = fetch.get(url, timeout=1200)
    if _is_html(data):
        raise RuntimeError(f"got an HTML page of {len(data)} bytes, not the file")
    write_atomic(out, data)
    logger.info("ok   %s (%d MB)", out, len(data) >> 20)


def extract(archive: Path) -> None:
    """Unpack next to the archive into `extracted/`, which appears only once bsdtar succeeds."""
    target = archive.with_name("extracted")
    if not archive.exists() or target.exists():
        return
    bsdtar = shutil.which("bsdtar")
    if bsdtar is None:
        logger.warning("bsdtar not found: %s left packed", archive)
        return
    partial = archive.with_name("extracted.part")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir()
    try:
        subprocess.run([bsdtar, "-xf", str(archive), "-C", str(partial)], check=True)
    except subprocess.CalledProcessError:
        shutil.rmtree(partial, ignore_errors=True)
        raise
    partial.rename(target)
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
        download_projects(fetch, source.url, out)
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


def select(sources: Sequence[Source], prefixes: Sequence[str]) -> list[Source]:
    """The sources whose id starts with one of `prefixes`; all of them when there are none."""
    return [s for s in sources if not prefixes or s.id.startswith(tuple(prefixes))]


def run(fetch: Fetcher, sources: Sequence[Source], out: Path) -> list[str]:
    """Download each source; return one line per failure, `<source id>: <what failed>`."""
    failures: list[str] = []
    for source in sources:
        try:
            failures += [f"{source.id}: {problem}" for problem in RUNNERS[source.kind](fetch, source, out)]
        except (*SOURCE_ERRORS, subprocess.CalledProcessError) as error:
            failures.append(f"{source.id}: {error}")
            logger.warning("FAIL %s: %s", source.id, error)
        except Exception as error:
            failures.append(f"{source.id}: unexpected {type(error).__name__}: {error}")
            logger.exception("FAIL %s (unexpected)", source.id)
    return failures
