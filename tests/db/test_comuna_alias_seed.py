"""The committed comuna aliases (data/seed/territory/comuna_aliases.csv) are well formed (HIF-86)."""

import csv
import re
from pathlib import Path

ALIASES = Path(__file__).resolve().parents[2] / "data/seed/territory/comuna_aliases.csv"
NAME_KEY = re.compile(r"^[a-z0-9]+( [a-z0-9]+)*$")  # the CHECK on comuna_alias.alias_key and comuna.name_key


def rows() -> list[dict[str, str]]:
    with ALIASES.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_every_alias_and_target_is_a_normalised_name_key() -> None:
    for row in rows():
        assert NAME_KEY.match(row["alias_key"]), row
        assert NAME_KEY.match(row["comuna_name_key"]), row
        assert row["note"].strip(), row


def test_aliases_are_unique_and_never_point_at_another_alias() -> None:
    aliases = [r["alias_key"] for r in rows()]
    assert len(aliases) == len(set(aliases))
    assert not {r["comuna_name_key"] for r in rows()} & set(aliases)
    assert all(r["alias_key"] != r["comuna_name_key"] for r in rows())


def test_the_snapshot_names_that_did_not_match_are_covered() -> None:
    """The three unmatched comuna names in the SEA inventory; Malleco is a province and stays unmatched."""
    assert {r["alias_key"] for r in rows()} >= {"paiguano", "treguaco", "ohiggins"}
    assert "malleco" not in {r["alias_key"] for r in rows()}
