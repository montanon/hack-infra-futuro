"""Static gates for the pitch deck in docs/pitch (HIF-105): no browser, no network.
The deck must stay offline, keep every number tied to docs/pitch/sources.md, keep the theme in
theme/ and keep its narration inside 3 minutes.
"""

import json
import math
import re
from datetime import date
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
PITCH = ROOT / "docs" / "pitch"
SOURCES = (PITCH / "sources.md").read_text(encoding="utf-8")
SOURCE_IDS = set(re.findall(r"^\| ([A-Z]\d+b?) \|", SOURCES, re.MULTILINE))
HAND_WRITTEN_SKIP = {"vendor", "geo", "node_modules", ".cache", "raw", "clips", "posters"}
SCANNED = ["index.html", "theme", "styles", "core", "scenes", "content"]
SVG_NS = "http://www.w3.org/2000/svg"  # an XML namespace identifier, not a request


def _data(name: str) -> dict[str, Any]:
    """Strict JSON after the `Pitch.<path> = ` assignment of a content/*.js file."""
    text = (PITCH / "content" / name).read_text(encoding="utf-8")
    start = re.search(r"^Pitch\.[\w.]+ = ", text, re.MULTILINE)
    assert start, name
    loaded: dict[str, Any] = json.loads(text[start.end() : text.rindex("}") + 1])
    return loaded


def _scanned_files() -> list[Path]:
    files: list[Path] = []
    for entry in SCANNED:
        path = PITCH / entry
        files += (
            [path]
            if path.is_file()
            else [p for p in path.rglob("*") if p.is_file() and p.suffix in {".js", ".css", ".html", ".svg"}]
        )
    return files


def _hand_written() -> list[Path]:
    out = []
    for p in PITCH.rglob("*"):
        rel = p.relative_to(PITCH)
        if not p.is_file() or HAND_WRITTEN_SKIP & set(rel.parts) or rel.name in {"manifest.js", "package-lock.json"}:
            continue
        if p.suffix in {".js", ".mjs", ".css", ".html", ".md", ".json", ".svg"}:
            out.append(p)
    return out


def test_hand_written_files_stay_under_400_lines() -> None:
    long = [str(p.relative_to(PITCH)) for p in _hand_written() if len(p.read_text(encoding="utf-8").splitlines()) > 400]
    assert long == []


def test_deck_never_touches_the_network() -> None:
    bad = []
    for p in _scanned_files():
        text = p.read_text(encoding="utf-8").replace(SVG_NS, "")
        if re.search(r"https?://|//cdn|@import\s+url\(|<link[^>]+href=\"//", text):
            bad.append(str(p.relative_to(PITCH)))
    assert bad == []


def test_colours_and_fonts_live_only_in_theme() -> None:
    bad = []
    for p in _scanned_files():
        if "theme" in p.relative_to(PITCH).parts:
            continue
        text = p.read_text(encoding="utf-8")
        if re.search(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?\b", text) or re.search(
            r"Avenir|Helvetica|Segoe|Arial|sans-serif|monospace|Menlo", text
        ):
            bad.append(str(p.relative_to(PITCH)))
    assert bad == []


def test_figures_and_sources_are_ids_of_sources_md() -> None:
    figures = _data("figures.js")
    assert SOURCE_IDS, "sources.md has no ID rows"
    assert set(figures) - SOURCE_IDS == set()
    assert {e["src"] for e in _data("dominga-timeline.js")["events"]} - SOURCE_IDS == set()
    sav = _data("savings.js")
    refs = {sav["C"]["src"], sav["sigma"]["src"], sav["expected"]["src"], *(s["src"] for s in sav["scenarios"])}
    assert refs - SOURCE_IDS == set()
    used = set()
    for p in (PITCH / "scenes").glob("*.js"):
        text = p.read_text(encoding="utf-8")
        used |= set(re.findall(r'Pitch\.fig\("([A-Z]\d+)"\)', text)) | set(
            re.findall(r'\b(?:fig|ratio): "([A-Z]\d+)"', text)
        )
    assert used - set(figures) == set()


def test_derived_figures_match_a_recomputation() -> None:
    figures = _data("figures.js")
    for key, fig in figures.items():
        calc = fig["calc"]
        if not calc:
            continue
        if "num" in calc:
            assert fig["value"] == pytest.approx(
                figures[calc["num"]]["value"] / calc["den"] * calc["scale"], abs=0.01
            ), key
        else:
            days = (date.fromisoformat(calc["to"]) - date.fromisoformat(figures[calc["from"]]["date"])).days
            assert fig["value"] == pytest.approx(days / 365.25, abs=0.05), key


def test_savings_model_rounds_down_to_the_published_values() -> None:
    sav = _data("savings.js")
    cost = _data("figures.js")[sav["C"]["fig"]]["value"]
    step = sav["roundDownTo"]
    results = {
        s["id"]: math.floor(cost * sav["sigma"]["value"] * s["q"] / step + 1e-9) * step for s in sav["scenarios"]
    }
    assert results == {k: v for k, v in sav["expected"].items() if k != "src"}
    assert "US$260 M" in SOURCES and "US$680 M" in SOURCES  # M6 row


def test_narration_fits_three_minutes() -> None:
    scenes = _data("notes.js")["scenes"]
    slots = sum(s["slotMs"] for s in scenes.values())
    assert 120_000 <= slots <= 180_000
    total = 0
    for sid, s in scenes.items():
        words = len(" ".join(s["notes_es"]).split())
        total += words
        assert words / 150 * 60_000 <= s["slotMs"], sid
    assert total / 130 * 60 <= 180


def test_every_scene_has_notes_and_a_script_tag() -> None:
    notes = _data("notes.js")["scenes"]
    html = (PITCH / "index.html").read_text(encoding="utf-8")
    ids = set()
    for p in (PITCH / "scenes").glob("s*.js"):
        text = p.read_text(encoding="utf-8")
        ids |= set(re.findall(r'^\s+id: "([\w-]+)",', text, re.MULTILINE))
        assert f'src="scenes/{p.name}"' in html, p.name
    assert ids == set(notes)


def test_vendor_licences_name_every_vendored_file() -> None:
    licences = (PITCH / "vendor" / "LICENSES.md").read_text(encoding="utf-8")
    assert [f.name for f in (PITCH / "vendor").iterdir() if f.name != "LICENSES.md" and f.name not in licences] == []
