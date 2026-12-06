"""Match findings to gold observations by document locator, and report.

A locator is `<document>#<anchor>` (`dia-cap1#1.5.1`, `dia-form#Vida Útil`) or a document
alone (`dia-anexo-3.3`). Both sides are normalised: Unicode NFKD with accents removed,
casefold, runs of spaces collapsed, trailing `.,;)` and spaces stripped.

A finding ref matches a gold ref when, after normalising:
1. they are equal; or
2. they name the same document and both anchors are numbered sections, and either the
   finding's section lies inside the gold one (`1.5.1.2` in `1.5.1`), or the finding's
   section contains the gold one and has at least two levels (`1.5` contains `1.5.1`; `1`
   is too broad and matches nothing).
A bare chapter or the bare form (`dia-cap1`, `dia-form`) matches nothing, even itself.

Each finding is credited to **one** observation: the not-yet-caught observation it matches
best (equal beats inside, inside beats contains; ties go to gold order), so citing many
locators in one finding cannot raise the score. A finding whose matches are all already
caught is listed under the best of them without extra credit. Findings are processed in
file order, so the result is deterministic. Findings that match nothing are noise.
"""

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field

from scripts.benchmark.findings import Finding
from scripts.benchmark.gold import GoldObservation

_SECTION = re.compile(r"^\d+(\.\d+)*$")
_BARE_DOC = re.compile(r"^dia-(cap\d+|form|inicio)$")
EQUAL, INSIDE, CONTAINS = 3, 2, 1


def normalise(ref: str) -> str:
    text = unicodedata.normalize("NFKD", ref)
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"[.,;)\s]+$", "", text)


def match_strength(finding_ref: str, gold_ref: str) -> int:
    """0 for no match, otherwise EQUAL, INSIDE or CONTAINS (see the module docstring)."""
    f, g = normalise(finding_ref), normalise(gold_ref)
    f_doc, _, f_anchor = f.partition("#")
    g_doc, _, g_anchor = g.partition("#")
    if not f_anchor and _BARE_DOC.match(f_doc):
        return 0
    if f == g:
        return EQUAL
    if f_doc != g_doc or not (_SECTION.match(f_anchor) and _SECTION.match(g_anchor)):
        return 0
    if f_anchor.startswith(g_anchor + "."):
        return INSIDE
    if g_anchor.startswith(f_anchor + ".") and f_anchor.count(".") >= 1:
        return CONTAINS
    return 0


def refs_match(finding_ref: str, gold_ref: str) -> bool:
    return match_strength(finding_ref, gold_ref) > 0


@dataclass
class ScoreResult:
    gold: list[str]
    caught: dict[str, list[str]] = field(default_factory=dict)
    noise: list[str] = field(default_factory=list)
    total_findings: int = 0


def score(gold: Sequence[GoldObservation], findings: Sequence[Finding]) -> ScoreResult:
    result = ScoreResult(gold=[g.obs_id for g in gold], total_findings=len(findings))
    for f in findings:
        strengths = [max((match_strength(fr, gr) for fr in f.refs for gr in g.refs), default=0) for g in gold]
        ranked = sorted(
            (i for i, s in enumerate(strengths) if s), key=lambda i: (gold[i].obs_id in result.caught, -strengths[i], i)
        )
        if not ranked:
            result.noise.append(f.id)
            continue
        result.caught.setdefault(gold[ranked[0]].obs_id, []).append(f.id)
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
