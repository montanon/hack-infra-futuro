"""The command `python -m scripts.geodata_download`: manifest, selection, failures, skipping."""

import json
import re
import subprocess
from pathlib import Path

import pytest

from scripts.geodata.http import USER_AGENT, Fetcher
from scripts.geodata.ipt import download_index
from scripts.geodata.manifest import DEFAULT_MANIFEST, KINDS, load_manifest
from scripts.geodata.run import RUNNERS
from scripts.geodata_download import DEFAULT_OUT, main
from tests.geodata.fakeweb import FakeWeb

ROOT = Path(__file__).resolve().parents[2]
BIG = b"PK" + b"\0" * 20_000  # downloads under 10 kB are treated as error pages


def write_manifest(tmp_path: Path) -> Path:
    path = tmp_path / "manifest.json"
    sources = [
        {"id": "aa-file", "kind": "file", "url": "https://a.example.org/a.zip", "dest": "a/a.zip"},
        {"id": "bb-layer", "kind": "arcgis", "url": "https://b.example.org/S/FeatureServer/0", "dest": "b"},
        {"id": "cc-file", "kind": "file", "url": "https://c.example.org/c.zip", "dest": "c/c.zip"},
    ]
    path.write_text(json.dumps({"sources": sources}))
    return path


def web_where_bb_fails() -> FakeWeb:
    return FakeWeb().on("a.example.org", body=BIG).on("c.example.org", body=BIG).on("b.example.org", status=500)


def run(tmp_path: Path, web: FakeWeb, *args: str) -> int:
    out = tmp_path / "out"
    argv = ["--out", str(out), "--manifest", str(write_manifest(tmp_path)), *args]
    return main(argv, fetcher=Fetcher(web, tries=1, sleep=lambda _: None))


def test_one_failing_source_does_not_stop_the_others(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(tmp_path, web_where_bb_fails()) == 1
    assert (tmp_path / "out" / "raw" / "a" / "a.zip").read_bytes() == BIG
    assert (tmp_path / "out" / "raw" / "c" / "c.zip").read_bytes() == BIG
    summary = capsys.readouterr().out
    assert "1 source(s) failed" in summary
    assert "bb-layer" in summary


def test_every_request_of_a_run_sends_the_honest_user_agent(tmp_path: Path) -> None:
    web = web_where_bb_fails()
    run(tmp_path, web)
    assert web.requests
    assert {r.get_header("User-agent") for r in web.requests} == {USER_AGENT}


def test_files_that_exist_are_skipped_on_a_rerun(tmp_path: Path) -> None:
    run(tmp_path, web_where_bb_fails())
    web = web_where_bb_fails()
    run(tmp_path, web)
    assert not any(h in u for u in web.urls() for h in ("a.example.org", "c.example.org"))


def test_prefixes_select_sources_and_a_clean_run_exits_zero(tmp_path: Path) -> None:
    web = web_where_bb_fails()
    assert run(tmp_path, web, "aa", "cc") == 0
    assert not any("b.example.org" in u for u in web.urls())


def test_an_html_page_instead_of_the_file_is_a_failure(tmp_path: Path) -> None:
    web = FakeWeb().on("example.org", body=b"<html><body>Access denied</body></html>")
    assert run(tmp_path, web, "aa") == 1
    assert not (tmp_path / "out" / "raw" / "a" / "a.zip").exists()


def test_the_default_output_is_the_private_submodule() -> None:
    assert DEFAULT_OUT == ROOT / "data" / "seia" / "geodata"


def test_the_shipped_manifest_is_valid() -> None:
    sources = load_manifest(DEFAULT_MANIFEST)
    ids = [s.id for s in sources]
    assert len(ids) == len(set(ids)) > 50
    assert {s.kind for s in sources} == KINDS
    for s in sources:
        assert s.url.startswith("https://"), s.id
        assert not Path(s.dest).is_absolute(), s.id
        assert ".." not in Path(s.dest).parts, s.id
        if s.layers is not None:
            re.compile(s.layers)


def test_a_manifest_entry_of_unknown_kind_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "m.json"
    path.write_text(json.dumps({"sources": [{"id": "x", "kind": "ftp", "url": "https://x", "dest": "x"}]}))
    with pytest.raises(ValueError, match="kind"):
        load_manifest(path)


def test_downloaded_data_outside_the_submodule_is_git_ignored() -> None:
    probe = subprocess.run(["git", "check-ignore", "-q", "data/geodata/layers/x.geojson"], cwd=ROOT, check=False)
    assert probe.returncode == 0


def test_every_kind_has_a_runner() -> None:
    assert set(RUNNERS) == KINDS


def test_the_submodule_itself_is_not_ignored() -> None:
    probe = subprocess.run(["git", "check-ignore", "-q", "data/seia"], cwd=ROOT, check=False)
    assert probe.returncode == 1


def test_portal_ipt_pages_each_instrument_type(tmp_path: Path) -> None:
    api = "https://api.example.org/instrumentos"
    web = (
        FakeWeb()
        .on("tipo=PRC", "page=1", body={"data": [{"id": 1}], "meta": {"lastPage": 2}})
        .on("tipo=PRC", "page=2", body={"data": [{"id": 2}], "meta": {"lastPage": 2}})
        .on("tipo=PS", status=500)
        .on(api, body={"data": [{"id": 9}], "meta": {"lastPage": 1}})
    )
    out = tmp_path / "ipt.json"
    failures = download_index(Fetcher(web, tries=1, sleep=lambda _: None), api, out)
    assert len(failures) == 1
    assert "PS" in failures[0]
    assert not out.exists(), "a partial index would be skipped as complete on the next run"


def test_portal_ipt_writes_the_index_when_every_type_answers(tmp_path: Path) -> None:
    api = "https://api.example.org/instrumentos"
    web = (
        FakeWeb()
        .on("tipo=PRC", "page=1", body={"data": [{"id": 1}], "meta": {"lastPage": 2}})
        .on("tipo=PRC", "page=2", body={"data": [{"id": 2}], "meta": {"lastPage": 2}})
        .on(api, body={"data": [{"id": 9}], "meta": {"lastPage": 1}})
    )
    out = tmp_path / "ipt.json"
    assert download_index(Fetcher(web, tries=1, sleep=lambda _: None), api, out) == []
    assert [r["id"] for r in json.loads(out.read_text())] == [1, 2, 9, 9, 9, 9]


def test_a_prefix_that_matches_no_source_exits_two(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    web = web_where_bb_fails()
    assert run(tmp_path, web, "zz-typo") == 2
    assert web.requests == []
    assert "no source" in capsys.readouterr().out


def test_an_unexpected_error_in_one_source_does_not_stop_the_others(tmp_path: Path) -> None:
    path = tmp_path / "manifest.json"
    sources = [
        {"id": "aa-seia", "kind": "seia", "url": "https://s.example.org", "dest": "sea"},
        {"id": "bb-file", "kind": "file", "url": "https://c.example.org/c.zip", "dest": "c/c.zip"},
    ]
    path.write_text(json.dumps({"sources": sources}))
    web = FakeWeb().on("s.example.org", body=b"PK" + b"\0" * 20_000).on("c.example.org", body=BIG)
    code = main(
        ["--out", str(tmp_path / "out"), "--manifest", str(path)], fetcher=Fetcher(web, tries=1, sleep=lambda _: None)
    )
    assert code == 1
    assert (tmp_path / "out" / "raw" / "c" / "c.zip").exists()


def test_a_large_html_page_instead_of_the_file_is_a_failure(tmp_path: Path) -> None:
    web = FakeWeb().on("example.org", body=b"<!DOCTYPE html><html>" + b" " * 20_000 + b"</html>")
    assert run(tmp_path, web, "aa") == 1
    assert not (tmp_path / "out" / "raw" / "a" / "a.zip").exists()


def test_a_small_file_that_exists_is_not_downloaded_again(tmp_path: Path) -> None:
    small = tmp_path / "out" / "raw" / "a" / "a.zip"
    small.parent.mkdir(parents=True)
    small.write_bytes(b"tiny but complete")
    web = web_where_bb_fails()
    run(tmp_path, web, "aa")
    assert web.requests == []
