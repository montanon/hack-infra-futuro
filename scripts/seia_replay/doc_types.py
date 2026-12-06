"""What each e-SEIA document type does to a case in the kernel (HIF-103).

Rules are patterns, not a list of exact types: some types carry the names of communities
(`Acta reunión Comunidad …`), and those names stay out of this public repository. Patterns
ignore case, and `.` stands for an accented letter, because some types reach us with broken
accents. The first rule whose scope and pattern match wins; no match is an error, so a new type
is never dropped in silence.

A rule maps a document to one of:
- `Step`: a kernel event, its actor, and the facts the document establishes;
- `Skip`: no change to the case (a notice, a forwarding letter, a meeting), counted in the report;
- `NotModelled`: an act the record shows but the kernel has no event for, reported as a rejection.
"""

import re
from dataclasses import dataclass, field

from platform_api.services.seia_fsm_gen import Actor, Event
from scripts.seia_replay.manifest import Doc


@dataclass(frozen=True)
class Step:
    """Fire `events` in order until the kernel accepts one (one document, one act)."""

    events: tuple[Event, ...]
    actor: Actor
    asserts: frozenset[str] = frozenset()  # facts the document itself establishes
    opens: str = ""  # "pac" or "pcpi": participation is open until the matching close
    closes: str = ""


@dataclass(frozen=True)
class Skip:
    why: str


@dataclass(frozen=True)
class NotModelled:
    why: str


Mapping = Step | Skip | NotModelled


class UnmappedDocTypeError(LookupError):
    """A document type no rule covers: add a rule, never a silent default."""


@dataclass(frozen=True)
class Rule:
    pattern: str
    mapping: Mapping | dict[str, Mapping]  # a dict picks by case kind: "dia" or "eia"
    scope: str = "any"  # "any", "index", a tab ("pac", "pcpi", "ghppi"), or "appeal"
    appeal_kind: str = ""  # with scope "appeal": a pattern on the appeal's kind
    compiled: re.Pattern[str] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "compiled", re.compile(self.pattern, re.IGNORECASE))

    def applies(self, doc: Doc) -> bool:
        if self.scope == "index" and (doc.part != "evaluacion" or doc.group):
            return False
        if self.scope in ("pac", "pcpi", "ghppi") and doc.group != self.scope:
            return False
        if self.scope == "appeal" and (
            doc.part != "recursos" or not re.search(self.appeal_kind, doc.group_kind, re.IGNORECASE)
        ):
            return False
        return bool(self.compiled.search(doc.doc_type))


def step(*events: Event, actor: Actor, asserts: tuple[str, ...] = (), opens: str = "", closes: str = "") -> Step:
    return Step(events, actor, frozenset(asserts), opens, closes)


FORWARDS = Skip("SEA forwards, notifies or asks for something; the case does not change")
MEETINGS = Skip("a meeting, a site visit or its minutes")
CLOCK = Skip("a suspension or extension of the legal period: the legal clock (HIF-18), not the kernel")
INSIDE_ACT = Skip("a paper inside a larger act that another document records")
NO_REPOSICION = NotModelled(
    "no kernel event: a recurso de reposición outside early termination (Ley 19.880 art. 59) is not modelled"
)
NO_INVALIDACION = NotModelled(
    "no kernel event: invalidación or an extraordinary review (Ley 19.880 arts. 53, 60) is not modelled"
)
DIA_LIST = step(Event.PUBLISH_DIA_LIST, actor=Actor.SEA)
EXTRACT = step(Event.PUBLISH_EXTRACT, actor=Actor.TITULAR)

RULES: tuple[Rule, ...] = (
    # Filing, admission, publications
    Rule(
        r"^Declaraci.n de impacto ambiental \(DIA\)$",
        step(Event.FILE_DIA, actor=Actor.TITULAR, asserts=("no_art_11_effect",)),
    ),
    Rule(r"^Estudio de impacto ambiental$", step(Event.FILE_EIA, actor=Actor.TITULAR)),
    Rule(r"^Resoluci.n de Admisibilidad$", step(Event.ADMIT, actor=Actor.SEA)),
    Rule(r"^(Carta visaci.n de extracto|Solicitud de Visaci.n Extracto|Extracto)$", INSIDE_ACT),
    Rule(r"^Carta de (env.o texto radiodifusi.n|visaci.n del texto para difusi.n)$", INSIDE_ACT),
    Rule(r"^Acreditaci.n aviso radial$", step(Event.PUBLISH_RADIO_NOTICES, actor=Actor.TITULAR)),
    Rule(r"publicaci.{1,2}n", {"dia": DIA_LIST, "eia": EXTRACT}),  # one record reads "publicaciÃ³n"
    # Agencies
    Rule(
        r"^(Oficio pronunciamiento|Of\. Complementario al Pronunciamiento|Oficio no participaci.n en la evaluaci.n)",
        step(Event.AGENCY_REPORT, actor=Actor.OAECA),
    ),
    Rule(r"^Visaci.n (con observaciones )?(del )?informe consolidado", step(Event.AGENCY_REPORT, actor=Actor.OAECA)),
    Rule(
        r"^Certificado PAS", Skip("SEA certifies a PAS's environmental content; the permit is granted outside the SEIA")
    ),
    # ICSARA, Adenda, ICE, RCA. A second ICSARA shows a round was left: the record asserts it.
    Rule(
        r"^Informe consolidado (complementario )?de solicitud de aclaraciones",
        step(Event.ISSUE_ICSARA, actor=Actor.SEA, asserts=("icsara_rounds_left",)),
    ),
    Rule(r"^Adenda( complementaria)?$", step(Event.FILE_ADENDA, actor=Actor.TITULAR)),
    Rule(
        r"^Informe consolidado de la evaluaci.n de impacto ambiental \(ICE\)$", step(Event.ISSUE_ICE, actor=Actor.SEA)
    ),
    # Every RCA among the four cases approved its project.
    Rule(r"^Resoluci.n de Calificaci.n Ambiental \(RCA\)$", step(Event.QUALIFY_FAVOURABLY, actor=Actor.SEA)),
    # Citizen participation (PAC)
    Rule(r"^Solicitud de inicio de PAC", step(Event.REQUEST_PAC, actor=Actor.CITIZEN)),
    Rule(
        r"^Resoluci.n que Resuelve Solicitud de Inicio de PAC$",
        step(Event.OPEN_PAC, actor=Actor.SEA, asserts=("pac_due",), opens="pac"),
    ),
    Rule(r"^Resoluci.n de NO Inicio de PAC$", Skip("SEA declined to open a PAC: nothing opens")),
    Rule(
        r"^Oficio (de )?env.o de (DIA|EIA) a (PAC|participaci.n ciudadana)$",
        {"dia": FORWARDS, "eia": step(Event.OPEN_PAC, actor=Actor.SEA, asserts=("pac_due",), opens="pac")},
    ),
    Rule(
        r"^Resoluci.n de apertura de PAC por modificaciones sustantivas",
        step(
            Event.OPEN_NEW_PARTICIPATION_ROUND,
            actor=Actor.SEA,
            asserts=("adenda_substantive", "new_round_due"),
            opens="pac",
        ),
    ),
    Rule(
        r"^Informe final PAC$",
        step(Event.CLOSE_NEW_PARTICIPATION_ROUND, Event.CLOSE_PAC, actor=Actor.SEA, closes="pac"),
    ),
    Rule(r"^Oficio env.o Adenda a participaci.n ciudadana$", FORWARDS),
    Rule(
        r"^(Observaci.n|Observacion|Actividad de PAC|Informe de actividad|Estrategia PAC)",
        Skip("a PAC input or activity"),
    ),
    Rule(r"^Anexo Participaci.n Ciudadana$", INSIDE_ACT),
    # Indigenous consultation (PCPI) and art. 86 meetings (GHPPI)
    Rule(
        r"^Resoluci.n de Inicio de Consulta Ind.gena$",
        step(Event.OPEN_PCPI, actor=Actor.SEA, asserts=("indigenous_directly_affected",), opens="pcpi"),
    ),
    Rule(r"^Resoluci.n de T.rmino de la Consulta$", step(Event.CLOSE_PCPI, actor=Actor.SEA, closes="pcpi")),
    Rule(r"^Carta solicitud de PCPI$", FORWARDS),
    Rule(r".", Skip("a letter, minute or notice inside the consultation"), scope="pcpi"),
    Rule(
        r"^Informe Final Reuniones con GHPPI$",
        step(Event.HOLD_INDIGENOUS_MEETINGS, actor=Actor.SEA, asserts=("indigenous_land_nearby",)),
    ),
    Rule(r".", MEETINGS, scope="ghppi"),
    # Withdrawal
    Rule(r"^Carta solicitud de desistimiento$", step(Event.WITHDRAW, actor=Actor.TITULAR)),
    Rule(r"^Resoluci.n de desistimiento$", Skip("SEA records the withdrawal the titular's letter made")),
    # Appeals
    Rule(
        r"^Recurso de reclamaci.n$",
        step(
            Event.FILE_RECLAMACION,
            actor=Actor.CITIZEN,
            asserts=("actor_has_standing", "within_reclamacion_period"),  # SEA admitted it
        ),
        scope="appeal",
        appeal_kind="Reclamaci",
    ),
    Rule(
        r"^Acuerdo Comit. de Ministros$",
        step(Event.REJECT_RECLAMACION, actor=Actor.MINISTERS),
        scope="appeal",
        appeal_kind=r"Reclamaci.*Rechazado",
    ),
    Rule(r".", INSIDE_ACT, scope="appeal", appeal_kind="Reclamaci"),
    Rule(
        r"^(Recurso de Invalidaci.n|Solicita lo que indica|Resoluci.n Inicia proceso de invalidaci.n"
        r"|Rechaza solicitud de invalidaci.n|Resuelve lo que Indica|Resoluci.n rechaza recurso administrativo)$",
        NO_INVALIDACION,
        scope="appeal",
        appeal_kind="invalidaci|Recurso Administrativo",
    ),
    Rule(
        r"^(Recurso de Reposici.n|Solicita lo que indica|Resuelve lo que Indica"
        r"|Resoluci.n rechaza recurso (de reposici.n|administrativo))$",
        NO_REPOSICION,
        scope="appeal",
        appeal_kind=".",  # also a reposición filed inside an invalidación
    ),
    Rule(r"^(Presentaci.n|Documento de Apoyo|Informe de Titular)$", INSIDE_ACT, scope="appeal"),
    # Papers that do not move the case
    Rule(
        r"^(Notificaci.n de documento|Oficio solicitud de evaluaci.n|Solicitud de evaluaci.n|Oficio de distribuci.n"
        r"|Oficio Reitera|Solicitud especial de pronunciamiento|Solicitud de visaci.n de ICE|Oficio env.o de RCA"
        r"|Solicitud de informe adicional|Oficio entrega informe adicional)",
        FORWARDS,
    ),
    Rule(
        r"^(Invitaci.n|Acta|Lista de Asistencia|Registro acta de Comit.|Registro de Acta Comisi.n|Visaci.n de acta"
        r"|Reuniones Preliminares)",
        MEETINGS,
    ),
    Rule(r"^(Carta solicitud de extensi.n|Resoluci.n de (Extensi.n de la Suspensi.n|ampliaci.n) de plazo)", CLOCK),
    Rule(
        r"^(Carta titular|Carta de respuesta|Documento (de apoyo|digital)|Resoluci.n Exenta"
        r"|Resoluci.n de rectificaci.n de documento)",
        INSIDE_ACT,
    ),
)


def classify(doc: Doc, kind: str) -> Mapping:
    """The mapping of the first rule that covers this document, for a case of this kind."""
    for rule in RULES:
        if rule.applies(doc):
            return rule.mapping[kind] if isinstance(rule.mapping, dict) else rule.mapping
    raise UnmappedDocTypeError(f"no rule for document type {doc.doc_type!r} ({doc.part}/{doc.group or 'index'})")
