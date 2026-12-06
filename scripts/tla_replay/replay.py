"""Step the generated SEIA kernel through a TLC behaviour of specs/seia_procedure (HIF-21).

The replay starts in `filed`, where the spec starts (its first step records file_dia or
file_eia; the kernel reaches `filed` from `to_be_filed`). It then feeds each kernel step to
`seia_fsm_gen.step` with the guard facts `guard_facts` derives from the spec state before the
step, and checks the kernel lands in the state the spec reached. Spec-level steps
(last.kernel = FALSE) are skipped, as `mapping.SKIPPED_EVENTS` says why.

Known differences the replay absorbs, from the spec header: request_pac folds in the SEA's order,
so the kernel reads `pac_due` as a fact; the spec allows one injunction per case where the kernel
allows more (the spec never asks for a second one, so the replay never meets it).

What the replay cannot check. The time facts (`EVENT_FACTS`, `FIRM_FACTS`) hold whenever the spec
takes the step, so a kernel guard made only of them never rejects. `actor_has_standing` holds for
both of the spec's challengers, and `icsara_rounds_left` is read only on adenda_review, where the
spec never issues an ICSARA. The case facts (`participation_closed`, `pac_open`, `pac_unopened`, `pcpi_open`, `pac_due`, `is_eia`/`is_dia`,
`indigenous_directly_affected`, `new_round_due`, `actor_filed_reclamacion`,
`injunction_within_6_months`) do come from the spec state, and a kernel guard on them can reject.
The filing itself (file_dia, file_eia) is not stepped: the replay starts in `filed`.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from platform_api.services.seia_fsm_gen import Rejection, Transition, step
from scripts.tla_replay.behaviours import Behaviour, Step
from scripts.tla_replay.mapping import ACTORS, EVENTS, SKIPPED_EVENTS, STATES

# Facts about time, which the spec does not count (its header: "a period that lapses is a step
# the clock may take"). A step the spec takes is one the law allows at that moment: an actor
# acts within its period, and a lapse step happens once the period has run out.
EVENT_FACTS: Mapping[str, frozenset[str]] = {
    "adenda_lapsed": frozenset({"adenda_deadline_lapsed"}),
    "open_new_participation_round": frozenset({"adenda_substantive"}),
    "permit_deemed_granted": frozenset({"permit_period_lapsed"}),
    "denounce_delay": frozenset({"decision_period_lapsed"}),
    "certify_deemed_approval": frozenset({"denuncia_plus_5_dias"}),
    "qualify_favourably": frozenset({"within_5_dias_of_denuncia"}),
    "qualify_unfavourably": frozenset({"within_5_dias_of_denuncia"}),
    "file_reclamacion": frozenset({"within_reclamacion_period"}),
    "deemed_rejection": frozenset(
        {"decision_requested", "decision_period_lapsed", "law_from_21850"}
    ),  # ADR-0033: the spec models current law
    "sue_in_tribunal": frozenset({"within_court_period"}),
    "appeal_interlocutory": frozenset({"within_interlocutory_period"}),
    "file_casacion": frozenset({"within_casacion_period"}),
    "reopen_after_annulment": frozenset({"casacion_period_lapsed"}),
}

# becomes_firm: which period ran out depends on where the RCA stood (Ley 19.300 arts. 20, 20 e;
# Ley 20.600 art. 26). Checked in order: "rca_" last, as the widest prefix.
FIRM_FACTS: tuple[tuple[str, str], ...] = (
    ("decided_on_", "court_period_lapsed"),
    ("reversed_to_", "court_period_lapsed"),
    ("sentenced_on_", "casacion_period_lapsed"),
    ("rca_", "reclamacion_period_lapsed"),
)

STATE_FACTS = frozenset(
    {
        "is_eia",
        "is_dia",
        "pac_due",
        "participation_closed",
        "pac_open",
        "pac_unopened",
        "pcpi_open",
        "indigenous_directly_affected",
        "icsara_rounds_left",
        "new_round_due",
        "actor_filed_reclamacion",
        "actor_has_standing",
        "injunction_within_6_months",
    }
)

FACTS_READ: frozenset[str] = (
    STATE_FACTS | frozenset().union(*EVENT_FACTS.values()) | frozenset(fact for _, fact in FIRM_FACTS)
)
"""Every fact `guard_facts` can return."""


def _state_facts(before: Step, actor: str) -> set[str]:
    spec = before.spec
    open_or_due = {"due", "open"}
    held = {
        "is_eia": spec.is_eia,
        "is_dia": not spec.is_eia,
        # The SEA's order to hold a DIA PAC is folded into request_pac (spec header).
        "pac_due": spec.pac == "due",
        # Kernel guard participation_closed = the spec's ParticipationClosed.
        "participation_closed": spec.pac not in open_or_due and spec.pcpi not in open_or_due,
        # Kernel guard pac_open: the spec's ClosePac needs pac = "open"; "due" counts too, because in
        # the app an EIA's PAC is open from admission without an opening step.
        "pac_open": spec.pac in open_or_due,
        # Kernel guard pac_unopened: the spec's OpenPac needs pac = "due" (never opened nor closed).
        "pac_unopened": spec.pac in {"na", "due"},
        # Kernel guard pcpi_open: the spec's ClosePcpi needs pcpi = "open"; "due" counts, as for the PAC.
        "pcpi_open": spec.pcpi in open_or_due,
        # The spec makes a PCPI due only for an EIA that directly affects indigenous groups (Init).
        "indigenous_directly_affected": spec.pcpi != "na",
        "icsara_rounds_left": not spec.adenda_used,
        # The spec's OpenNewParticipationRound guard: an EIA, or a DIA that had PAC.
        "new_round_due": spec.is_eia or spec.pac != "na",
        "actor_filed_reclamacion": spec.claimed.get(actor, False),
        # Both of the spec's challengers (Parties) have standing (Ley 19.300 art. 20; Ley 19.880 art. 21).
        "actor_has_standing": actor in spec.claimed,
        # The spec grants one injunction per case, the 6 months of Ley 20.600 art. 24.
        "injunction_within_6_months": not spec.injunction,
    }
    return {fact for fact, holds in held.items() if holds}


def guard_facts(before: Step, step_: Step) -> frozenset[str]:
    """The facts the kernel's guards read for `step_`, from the spec state `before` it.

    Two kinds: facts of the case (EIA or DIA, PAC and PCPI, who filed a reclamación, ...) read
    from the spec variables, and facts of time (`EVENT_FACTS`, `FIRM_FACTS`), which the spec's
    taking the step implies. The one place the replay computes facts.
    """
    facts = _state_facts(before, step_.actor) | EVENT_FACTS.get(step_.event, frozenset())
    if step_.event == "becomes_firm":
        facts |= {next(fact for prefix, fact in FIRM_FACTS if before.state.startswith(prefix))}
    return frozenset(facts)


@dataclass(frozen=True)
class Accepted:
    """The kernel took every kernel step: the rows it fired, and the indexes of the skipped steps."""

    rows: tuple[Transition, ...]
    skipped: tuple[int, ...]


@dataclass(frozen=True)
class Disagreement:
    """The kernel rejected step `index`, or reached another state than the spec."""

    behaviour: str
    index: int
    event: str
    actor: str
    state: str
    reason: str

    def __str__(self) -> str:
        return f"{self.behaviour} step {self.index}: {self.actor} {self.event} in {self.state}: {self.reason}"


def replay(behaviour: Behaviour) -> Accepted | Disagreement:
    """Replay `behaviour` from `filed`, one kernel step at a time; the first disagreement ends it."""
    first = behaviour.steps[0]
    filing = "file_eia" if first.spec.is_eia else "file_dia"
    if first.state != "filed" or first.event != filing:
        raise ValueError(f"{behaviour.name}: a behaviour starts with a filing in `filed`, not {first}")
    rows: list[Transition] = []
    skipped: list[int] = []
    before = first
    for index, current in enumerate(behaviour.steps[1:], start=1):
        if not current.kernel:
            if current.event not in SKIPPED_EVENTS or current.state != before.state:
                raise ValueError(f"{behaviour.name} step {index}: unexpected spec-level step {current}")
            skipped.append(index)
            before = current
            continue
        state = STATES[before.state]
        result = step(state, EVENTS[current.event], ACTORS[current.actor], guard_facts(before, current))
        if isinstance(result, Rejection):
            return Disagreement(behaviour.name, index, current.event, current.actor, before.state, result.reason)
        if result.target is not STATES[current.state]:
            reason = f"the kernel reached {result.target.value}, the spec {current.state}"
            return Disagreement(behaviour.name, index, current.event, current.actor, before.state, reason)
        rows.append(result)
        before = current
    return Accepted(tuple(rows), tuple(skipped))
