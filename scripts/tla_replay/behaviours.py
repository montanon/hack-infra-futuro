"""The committed TLC behaviours of specs/seia_procedure: where they live, their format, their spec hash.

A behaviours file is JSON: a `header` (the sha256 of the spec files it was generated from, the
TLC config, seed, number of traces and depth) and `behaviours`, each a name and its steps. A step
is what the spec's `last` and `st` hold after it (event, actor, kernel flag, state) plus the
rest of the spec state in `spec`, from which the replay derives the kernel's guard facts.
"""

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC_DIR = ROOT / "specs" / "seia_procedure"
BEHAVIOURS_DIR = ROOT / "tests" / "kernel" / "tla_behaviours"
GOOD = BEHAVIOURS_DIR / "seia_procedure.json"
BUGGY = BEHAVIOURS_DIR / "seia_procedure_buggy.json"
SPEC_SUFFIXES = (".tla", ".cfg")


def spec_sha256(spec_dir: Path = SPEC_DIR) -> str:
    """The spec's version: every .tla and .cfg file in the spec directory, by name, line endings normalised."""
    digest = hashlib.sha256()
    for path in sorted(p for p in spec_dir.iterdir() if p.is_file() and p.suffix in SPEC_SUFFIXES):
        digest.update(path.name.encode())
        digest.update(b"\0")
        digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


@dataclass(frozen=True)
class SpecVars:
    """The spec variables besides `st` and `last` (SeiaProcedure.tla, VARIABLES)."""

    clock: str
    reports: Mapping[str, str]
    pac: str
    pcpi: str
    is_eia: bool
    ice: bool
    adenda_used: bool
    new_round_used: bool
    permit_asked: bool
    claimed: Mapping[str, bool]
    injunction: bool
    interloc: str
    remands: int


@dataclass(frozen=True)
class Step:
    """One step of a behaviour: the spec's `last` after it, its `st`, and the other variables."""

    event: str
    actor: str
    state: str
    kernel: bool
    spec: SpecVars


@dataclass(frozen=True)
class Behaviour:
    name: str
    steps: tuple[Step, ...]


@dataclass(frozen=True)
class Header:
    spec_sha256: str
    config: str
    seed: int
    num: int
    depth: int


@dataclass(frozen=True)
class BehavioursFile:
    header: Header
    behaviours: tuple[Behaviour, ...]


def _get[T](data: Mapping[str, object], key: str, kind: type[T]) -> T:
    value = data[key]
    if not isinstance(value, kind):
        raise TypeError(f"{key}: expected {kind.__name__}, got {value!r}")
    return value


def _str_map[T](data: Mapping[str, object], key: str, kind: type[T]) -> dict[str, T]:
    raw = _get(data, key, dict)
    out: dict[str, T] = {}
    for k, v in raw.items():
        if not isinstance(k, str) or not isinstance(v, kind):
            raise TypeError(f"{key}: expected str -> {kind.__name__}, got {k!r}: {v!r}")
        out[k] = v
    return out


def _spec_vars(data: Mapping[str, object]) -> SpecVars:
    return SpecVars(
        clock=_get(data, "clock", str),
        reports=_str_map(data, "reports", str),
        pac=_get(data, "pac", str),
        pcpi=_get(data, "pcpi", str),
        is_eia=_get(data, "isEia", bool),
        ice=_get(data, "ice", bool),
        adenda_used=_get(data, "adendaUsed", bool),
        new_round_used=_get(data, "newRoundUsed", bool),
        permit_asked=_get(data, "permitAsked", bool),
        claimed=_str_map(data, "claimed", bool),
        injunction=_get(data, "injunction", bool),
        interloc=_get(data, "interloc", str),
        remands=_get(data, "remands", int),
    )


def _step(data: Mapping[str, object]) -> Step:
    return Step(
        event=_get(data, "event", str),
        actor=_get(data, "actor", str),
        state=_get(data, "state", str),
        kernel=_get(data, "kernel", bool),
        spec=_spec_vars(_get(data, "spec", dict)),
    )


def load(path: Path) -> BehavioursFile:
    """Read a behaviours file, checking every field's type."""
    data = json.loads(path.read_text(encoding="utf-8"))
    header = _get(data, "header", dict)
    behaviours = tuple(
        Behaviour(name=_get(b, "name", str), steps=tuple(_step(s) for s in _get(b, "steps", list)))
        for b in _get(data, "behaviours", list)
    )
    return BehavioursFile(
        header=Header(
            spec_sha256=_get(header, "spec_sha256", str),
            config=_get(header, "config", str),
            seed=_get(header, "seed", int),
            num=_get(header, "num", int),
            depth=_get(header, "depth", int),
        ),
        behaviours=behaviours,
    )
