"""Match findings to gold observations by document locator, and report.

A finding catches an observation when one of its refs and one of the observation's refs name
the same document and the same place, ignoring case:
- equal anchors (`dia-cap1#Tabla 1-4`);
- or numbered sections where one is a parent of the other (`dia-cap1#1.5` and
  `dia-cap1#1.5.1`, but not `1.6.3` and `1.6.30`).
A ref with no anchor (a whole chapter) catches nothing, so a checker cannot score by citing
every chapter. Findings that catch nothing are reported as noise.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from scripts.benchmark.findings import Finding
from scripts.benchmark.gold import GoldObservation

_SECTION = re.compile(r"^\d+(\.\d+)*$")


@dataclass
class ScoreResult:
    gold: list[str]
    caught: dict[str, list[str]] = field(default_factory=dict)
    noise: list[str] = field(default_factory=list)
    total_findings: int = 0


def _split(ref: str) -> tuple[str, str] | None:
    doc, sep, anchor = ref.strip().lower().partition("#")
    if not sep or not doc.strip() or not anchor.strip():
        return None
    return doc.strip(), anchor.strip()


def refs_match(a: str, b: str) -> bool:
    pa, pb = _split(a), _split(b)
    if pa is None or pb is None or pa[0] != pb[0]:
        return False
    x, y = pa[1], pb[1]
    if x == y:
        return True
    if _SECTION.match(x) and _SECTION.match(y):
        shorter, longer = sorted((x, y), key=len)
        return longer.startswith(shorter + ".")
    return False


def score(gold: Sequence[GoldObservation], findings: Sequence[Finding]) -> ScoreResult:
    result = ScoreResult(gold=[g.obs_id for g in gold], total_findings=len(findings))
    for f in findings:
        hits = [g.obs_id for g in gold if any(refs_match(fr, gr) for fr in f.refs for gr in g.refs)]
        if not hits:
            result.noise.append(f.id)
        for obs_id in hits:
            result.caught.setdefault(obs_id, []).append(f.id)
    return result


def format_report(result: ScoreResult) -> str:
    n_gold, n_caught = len(result.gold), len(result.caught)
    pct = round(100 * n_caught / n_gold) if n_gold else 0
    lines = [
        f"caught {n_caught} of {n_gold} pre-filing detectable observations ({pct}%)",
        f"noise: {len(result.noise)} of {result.total_findings} findings matched no detectable observation",
        "",
    ]
    width = max((len(o) for o in result.gold), default=0)
    for obs_id in result.gold:
        hits = result.caught.get(obs_id)
        lines.append(f"{obs_id:<{width}}  caught  {', '.join(hits)}" if hits else f"{obs_id:<{width}}  missed")
    if result.noise:
        lines += ["", "unmatched findings: " + ", ".join(result.noise)]
    return "\n".join(lines) + "\n"
