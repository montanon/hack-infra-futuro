"""Regenerate the committed TLC behaviours of specs/seia_procedure (HIF-21).

    uv run python -m scripts.tla_replay.simulate               # TLC in Docker, as `make tla`
    uv run python -m scripts.tla_replay.simulate --java local  # TLC on a local Java

TLC runs in simulation mode with a fixed seed and one worker, so the same spec gives the same
behaviours. It uses the tla2tools.jar and the Docker image pinned in scripts/checks/tla_check.sh.
Two files are written under tests/kernel/tla_behaviours/, each with the sha256 of the spec files:
  - seia_procedure.json: KEEP of NUM random behaviours of SeiaProcedure.cfg (the design), chosen
    so that together they take every step (state, event, actor) the NUM behaviours take;
  - seia_procedure_buggy.json: the counterexample TLC finds for SeiaProcedure_buggy.cfg.
`make tla-behaviours` runs this; a test fails while the spec has changed since the last run.
"""

import argparse
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path

from scripts.tla_replay.behaviours import BUGGY, GOOD, ROOT, SPEC_DIR, spec_sha256

TLA_CHECK = ROOT / "scripts" / "checks" / "tla_check.sh"
WORK = ROOT / ".cache" / "tla-simulate"
MODULE = "SeiaProcedure.tla"
SEED = 2121
NUM = 6000  # behaviours simulated: enough to take every event of the spec
KEEP = 100  # behaviours committed
BUGGY_NUM = 100_000  # an upper bound: TLC stops at the first counterexample
DEPTH = 60  # the longest behaviour seen is under 30 steps; the rest is the Done stutter
BUGGY_INVARIANT = "IceOnlyOnSettledReports"

type TlaValue = str | int | bool | list[TlaValue] | dict[str, TlaValue]


# ── TLC's state dumps ───────────────────────────────────────────────────────────

_TOKEN = re.compile(r'\s*("(?:[^"\\]|\\.)*"|\|->|:>|@@|<<|>>|[\[\](),{}]|-?\d+|[A-Za-z_]\w*)')
# Opening lexeme -> (arrow, separator, closing lexeme); no arrow: a sequence or a set.
_COMPOUND: dict[str, tuple[str, str, str]] = {
    "[": ("|->", ",", "]"),
    "(": (":>", "@@", ")"),
    "<<": ("", ",", ">>"),
    "{": ("", ",", "}"),
}
_BOOLEANS = {"TRUE": True, "FALSE": False}
_STATE_HEADER = re.compile(r"^(?:STATE_\d+ ==|State \d+: .*)\s*$")


class _Parser:
    """A TLA+ value as TLC prints it: strings, integers, booleans, model values, records,
    functions (a1 :> v @@ a2 :> w), sequences and sets."""

    def __init__(self, text: str) -> None:
        self.tokens = [m.group(1) for m in _TOKEN.finditer(text)]
        self.pos = 0

    def take(self, expected: str | None = None) -> str:
        lexeme = self.tokens[self.pos]
        if expected is not None and lexeme != expected:
            raise ValueError(f"expected {expected!r}, got {lexeme!r} in {' '.join(self.tokens)}")
        self.pos += 1
        return lexeme

    def peek(self) -> str:
        return self.tokens[self.pos]

    def value(self) -> TlaValue:
        lexeme = self.take()
        if lexeme in _COMPOUND:
            arrow, separator, close = _COMPOUND[lexeme]
            return self.pairs(arrow, separator, close) if arrow else self.items(close)
        if lexeme.startswith('"'):
            return str(json.loads(lexeme))
        if lexeme in _BOOLEANS:
            return _BOOLEANS[lexeme]
        if lexeme.lstrip("-").isdigit():
            return int(lexeme)
        return lexeme  # a model value, such as an agency a1

    def pairs(self, arrow: str, separator: str, close: str) -> dict[str, TlaValue]:
        out: dict[str, TlaValue] = {}
        while True:
            key = self.value()
            self.take(arrow)
            out[str(key)] = self.value()
            if self.take() == close:
                return out
            self.pos -= 1
            self.take(separator)

    def items(self, close: str) -> list[TlaValue]:
        out: list[TlaValue] = []
        while self.peek() != close:
            out.append(self.value())
            if self.peek() == ",":
                self.take()
        self.take(close)
        return out


def parse_value(text: str) -> TlaValue:
    parser = _Parser(text)
    value = parser.value()
    if parser.pos != len(parser.tokens):
        raise ValueError(f"trailing tokens in {text!r}")
    return value


def parse_states(text: str) -> list[dict[str, TlaValue]]:
    """The states of a TLC trace file (STATE_n ==) or of an error trace on stdout (State n: <...>).

    Each state is a conjunction of `/\\ var = value` lines, a long value wrapping onto lines of
    its own; a blank line ends the state."""
    states: list[dict[str, TlaValue]] = []
    conjuncts: list[str] | None = None

    def close() -> None:
        if conjuncts is not None:
            pairs = (c.partition(" = ") for c in conjuncts)
            states.append({name.strip(): parse_value(value) for name, _, value in pairs})

    for line in text.splitlines():
        if _STATE_HEADER.match(line):
            close()
            conjuncts = []
        elif conjuncts is None:
            continue
        elif not line.strip() or line.startswith("="):
            close()
            conjuncts = None
        elif line.startswith("/\\ "):
            conjuncts.append(line[3:])
        elif conjuncts:
            conjuncts[-1] += " " + line.strip()
    close()
    return states


def to_steps(states: Sequence[dict[str, TlaValue]]) -> list[dict[str, TlaValue]]:
    """One step per state, from `last` and `st`; a repeated state (the Done stutter) is no step."""
    steps: list[dict[str, TlaValue]] = []
    previous: dict[str, TlaValue] | None = None
    for state in states:
        if state == previous:
            continue
        previous = state
        last = state["last"]
        if not isinstance(last, dict):
            raise TypeError(f"last is not a record: {last!r}")
        spec = {k: v for k, v in state.items() if k not in {"st", "last"}}
        steps.append(
            {
                "event": last["event"],
                "actor": last["actor"],
                "state": state["st"],
                "kernel": last["kernel"],
                "spec": spec,
            }
        )
    return steps


# ── Running TLC ─────────────────────────────────────────────────────────────────


def tlc_pins() -> tuple[str, str, str]:
    """The tla2tools.jar version, its sha256 and the Java image, as scripts/checks/tla_check.sh pins them."""
    text = TLA_CHECK.read_text(encoding="utf-8")

    def pin(name: str) -> str:
        found = re.search(rf'^{name}="([^"]+)"$', text, re.MULTILINE)
        if found is None:
            raise SystemExit(f"tla_replay: {name} is not pinned in {TLA_CHECK.relative_to(ROOT)}")
        return found.group(1)

    return pin("VERSION"), pin("SHA256"), pin("IMAGE")


def ensure_jar(version: str, sha256: str) -> Path:
    jar = ROOT / ".cache" / f"tla2tools-{version}.jar"
    if not jar.is_file():
        jar.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://github.com/tlaplus/tlaplus/releases/download/{version}/tla2tools.jar"
        subprocess.run(["curl", "-fsSL", "-o", f"{jar}.part", url], check=True)
        Path(f"{jar}.part").rename(jar)
    actual = hashlib.sha256(jar.read_bytes()).hexdigest()
    if actual != sha256:
        jar.unlink()
        raise SystemExit(f"tla_replay: checksum mismatch for {jar} (got {actual})")
    return jar


def run_tlc(config: str, tlc_args: Sequence[str], *, docker_image: str | None, jar: Path) -> str:
    """Run TLC on SeiaProcedure with `config`; its whole output. One worker keeps the seed's runs equal."""
    meta = WORK / "meta" / Path(config).stem
    java = ["java", "-XX:+UseParallelGC", "-cp", str(jar), "tlc2.TLC", "-workers", "1", "-deadlock"]
    java += ["-metadir", str(meta), "-config", config, *tlc_args, MODULE]
    if docker_image is None:
        proc = subprocess.run(java, cwd=SPEC_DIR, capture_output=True, text=True, check=False)
        return proc.stdout + proc.stderr
    name = f"hif-tla-simulate-{os.getpid()}"
    command = ["docker", "run", "--name", name, "-v", f"{ROOT}:{ROOT}", "-w", str(SPEC_DIR), docker_image, *java]
    try:
        proc = subprocess.run(command, capture_output=True, text=True, check=False)
    finally:
        subprocess.run(["docker", "container", "remove", "--force", name], capture_output=True, check=False)
    return proc.stdout + proc.stderr


def _trace_order(path: Path) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", path.name))


def simulate_good(*, docker_image: str | None, jar: Path) -> list[list[dict[str, TlaValue]]]:
    traces = WORK / "traces"
    shutil.rmtree(traces, ignore_errors=True)
    traces.mkdir(parents=True)
    args = ["-simulate", f"file={traces / 'trace'},num={NUM}", "-depth", str(DEPTH), "-seed", str(SEED)]
    out = run_tlc("SeiaProcedure.cfg", args, docker_image=docker_image, jar=jar)
    if "Error:" in out or "Finished" not in out:
        raise SystemExit(f"tla_replay: TLC failed on SeiaProcedure.cfg\n{out[-3000:]}")
    behaviours: list[list[dict[str, TlaValue]]] = []
    seen: set[str] = set()
    for path in sorted(traces.glob("trace_*"), key=_trace_order):
        steps = to_steps(parse_states(path.read_text(encoding="utf-8")))
        key = json.dumps(steps, sort_keys=True)
        if key not in seen:
            seen.add(key)
            behaviours.append(steps)
    shutil.rmtree(traces)
    return behaviours


def _moves(steps: Sequence[dict[str, TlaValue]]) -> set[tuple[str, str, str]]:
    return {(str(a["state"]), str(b["event"]), str(b["actor"])) for a, b in itertools.pairwise(steps)}


def select(behaviours: Sequence[list[dict[str, TlaValue]]], keep: int) -> list[list[dict[str, TlaValue]]]:
    """Up to `keep` behaviours, in TLC's order: first a greedy cover of every step (state, event,
    actor) the behaviours take, the earliest behaviour winning a tie; then the earliest of the rest."""
    moves = [_moves(b) for b in behaviours]
    uncovered = set().union(*moves)
    chosen: set[int] = set()
    while uncovered and len(chosen) < keep:
        best = max(range(len(behaviours)), key=lambda i: (len(moves[i] & uncovered), -i))
        chosen.add(best)
        uncovered -= moves[best]
    if uncovered:
        raise SystemExit(f"tla_replay: {keep} behaviours cannot cover {len(uncovered)} more steps; raise KEEP")
    rest = (i for i in range(len(behaviours)) if i not in chosen)
    chosen.update(itertools.islice(rest, keep - len(chosen)))
    return [behaviours[i] for i in sorted(chosen)]


def simulate_buggy(*, docker_image: str | None, jar: Path) -> list[dict[str, TlaValue]]:
    args = ["-simulate", f"num={BUGGY_NUM}", "-depth", str(DEPTH), "-seed", str(SEED)]
    out = run_tlc("SeiaProcedure_buggy.cfg", args, docker_image=docker_image, jar=jar)
    marker = f"Error: Invariant {BUGGY_INVARIANT} is violated."
    if marker not in out:
        raise SystemExit(f"tla_replay: TLC found no {BUGGY_INVARIANT} counterexample\n{out[-3000:]}")
    return to_steps(parse_states(out.split(marker, 1)[1]))


def write(path: Path, config: str, num: int, kept: str, behaviours: Sequence[Sequence[dict[str, TlaValue]]]) -> None:
    """One behaviour step per line, so a regeneration diffs step by step."""
    header = {
        "spec_sha256": spec_sha256(),
        "spec": f"specs/seia_procedure/{MODULE}",
        "config": config,
        "seed": SEED,
        "num": num,
        "depth": DEPTH,
        "kept": kept,
        "regenerate": "make tla-behaviours",
    }
    blocks = []
    for n, steps in enumerate(behaviours):
        lines = ",\n".join(f"    {json.dumps(s, ensure_ascii=False, sort_keys=True)}" for s in steps)
        name = json.dumps(f"{path.stem}-{n:03d}")
        blocks.append(f'  {{"name": {name}, "steps": [\n{lines}\n  ]}}')
    body = ",\n".join(blocks)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'{{"header": {json.dumps(header, indent=2)},\n"behaviours": [\n{body}\n]}}\n', encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--java", choices=["docker", "local"], default="docker", help="where TLC's Java runs")
    args = parser.parse_args(argv)
    version, sha256, image = tlc_pins()
    jar = ensure_jar(version, sha256)
    docker_image = image if args.java == "docker" else None
    simulated = simulate_good(docker_image=docker_image, jar=jar)
    good = select(simulated, KEEP)
    write(
        GOOD,
        "SeiaProcedure.cfg",
        NUM,
        f"{KEEP}: a greedy cover of every (state, event, actor) step, then TLC order",
        good,
    )
    buggy = simulate_buggy(docker_image=docker_image, jar=jar)
    write(BUGGY, "SeiaProcedure_buggy.cfg", BUGGY_NUM, f"the first {BUGGY_INVARIANT} counterexample", [buggy])
    print(f"tla_replay: {len(good)} of {len(simulated)} distinct behaviours -> {GOOD.relative_to(ROOT)}")
    print(f"tla_replay: 1 counterexample ({len(buggy)} steps) -> {BUGGY.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
