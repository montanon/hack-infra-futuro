"""What each e-SEIA document type does to a case in the kernel (HIF-103).

Some types carry the names of communities or people (`Acta reunión Comunidad …`), and those names
stay out of this public repository and out of the report. So a rule whose document can be printed
(a `Step` or a `NotModelled`) matches one whole known type, `^…$`; only a `Skip`, which is never
printed, may match by prefix. There is no catch-all: no match is an error, which never echoes
the type, so a new type is neither dropped in silence nor leaked. Patterns ignore case, and `.`
stands for an accented letter, because some types reach us with broken accents. The first rule
whose scope and pattern match wins.

A rule maps a document to one of:
- `Step`: a kernel event, its actor, and the facts the document establishes;
- `Skip`: no change to the case (a notice, a forwarding letter, a meeting), counted in the report;
- `NotModelled`: an act the record shows but the kernel has no event for, reported as a rejection.

A fact a `Step` asserts is taken from the record, not checked: an ICSARA's existence asserts a
round was left. A reclamación's standing and timeliness come from SEA's admission of it ("admite a
trámite", `ADMITS`) anywhere in its appeal group, not from the appeal existing: the period runs
from notification to each claimant, which the record does not hold (HIF-128). One admission
covers every reclamación in its group; the record does not pair them, and the report counts each. Those guards cannot
reject once asserted, so the report counts, per case, every guard asserted instead of checked.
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
    qualifies: bool = False  # the RCA: its event is the case's recorded outcome, never assumed
    if_admitted: frozenset[str] = frozenset()  # facts held only when SEA admitted the appeal (`ADMITS`)


@dataclass(frozen=True)
class Skip:
    why: str


@dataclass(frozen=True)
class NotModelled:
    why: str


Mapping = Step | Skip | NotModelled


class UnmappedDocTypeError(LookupError):
    """A document type no rule covers: add a rule, never a silent default.

    The message names where the document is, never its type (it may carry a name); the type is
    on `.doc_type` for whoever runs the replay locally.
    """

    def __init__(self, doc: Doc) -> None:
        super().__init__(f"no rule for document {doc.no} of {doc.part}/{doc.group or 'index'}")
        self.doc_type = doc.doc_type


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


QUALIFY = Step((), Actor.SEA, qualifies=True)
ADMITS = re.compile(r"^Resoluci.n admite a tr.mite recurso de reclamaci.n$", re.IGNORECASE)
# The SEA opens the procedure only on a request it admits (Ley 19.880 art. 53): standing and the
# period then hold for that request, as `ADMITS` does for a reclamación
INVALIDACION_KIND = "invalidaci"
"""The appeal kind of an invalidación, as the appeals tab names it (a pattern on `group_kind`)."""

REPOSICION_NOT_JUDGED = NotModelled(
    "a reposición's period and the filer's standing need the challenged act's notification date "
    "and the filer, which the record does not give (HIF-174)"
)

OPENS_INVALIDACION = re.compile(r"^Resoluci.n Inicia proceso de invalidaci.n$", re.IGNORECASE)


FORWARDS = Skip("SEA forwards, notifies or asks for something; the case does not change")
MEETINGS = Skip("a meeting, a site visit or its minutes")
CLOCK = Skip("a suspension or extension of the legal period: the legal clock (HIF-18), not the kernel")
INSIDE_ACT = Skip("a paper inside a larger act that another document records")
NO_RECURSO_KIND = NotModelled(
    "no kernel event: a 'Recurso Administrativo' whose kind (invalidación or reposición) the record does not give"
)
NO_OUTCOME = NotModelled("no kernel event: a Comité de Ministros decision other than rejection is not modelled here")
DIA_LIST = step(Event.PUBLISH_DIA_LIST, actor=Actor.SEA)
EXTRACT = step(Event.PUBLISH_EXTRACT, actor=Actor.TITULAR)
OPEN_PAC = step(Event.OPEN_PAC, actor=Actor.SEA, asserts=("pac_due",), opens="pac")

RULES: tuple[Rule, ...] = (
    # Filing and admission
    Rule(
        r"^Declaraci.n de impacto ambiental \(DIA\)$",
        step(Event.FILE_DIA, actor=Actor.TITULAR, asserts=("no_art_11_effect",)),
    ),
    Rule(r"^Estudio de impacto ambiental$", step(Event.FILE_EIA, actor=Actor.TITULAR)),
    Rule(r"^Resoluci.n de Admisibilidad$", step(Event.ADMIT, actor=Actor.SEA)),
    # Publications. The index holds the record; the pac and pcpi tabs repeat some of it.
    Rule(r"^Acreditaci.n aviso radial$", step(Event.PUBLISH_RADIO_NOTICES, actor=Actor.TITULAR)),
    Rule(
        r"^(Publicaci.n extracto en diario oficial|Publicaci.n en diario Las .ltimas Noticias"
        r"|Registro de publicaci.n en (Diario Oficial|diario de circulaci.n nacional o regional)"
        r"|Registro de publicaci.{1,2}n del extracto de modificaciones sustantivas a la EIA en "  # one reads "publicaciÃ³n"
        r"(Diario Oficial|diario Las .ltimas Noticias|peri.dico de circulaci.n regional o nacional))$",
        {"dia": DIA_LIST, "eia": EXTRACT},
        scope="index",
    ),
    Rule(r"^(Registro de )?Publicaci", Skip("the index records the same publication"), scope="pac"),
    Rule(r"^(Carta visaci.n de extracto|Solicitud de Visaci.n Extracto|Extracto)$", INSIDE_ACT),
    Rule(r"^Carta de (env.o texto radiodifusi.n|visaci.n del texto para difusi.n)$", INSIDE_ACT),
    # Agencies
    Rule(
        r"^(Oficio pronunciamiento (con observaciones (a la DIA|al EIA|sobre adenda)|conforme sobre (DIA|EIA|adenda)"
        r"|Gobierno Regional|Municipalidad)|Of\. Complementario al Pronunciamiento con Observaciones"
        r"|Oficio no participaci.n en la evaluaci.n)$",
        step(Event.AGENCY_REPORT, actor=Actor.OAECA),
    ),
    Rule(
        r"^Visaci.n (con observaciones del )?informe consolidado de la evaluaci.n$",
        step(Event.VISA_ICE, actor=Actor.OAECA),
    ),
    Rule(r"^Certificado PAS", Skip("SEA certifies a PAS's environmental content; the permit is granted outside")),
    # ICSARA, Adenda, ICE, RCA. The ICSARA's existence is the record that a round was left.
    Rule(
        r"^Informe consolidado (complementario )?de solicitud de aclaraciones, rectificaciones (y/)?o ampliaciones "
        r"(a la DIA|al EIA|complementario|a la Adenda DIA)( \(ICSARA\))?$",
        step(Event.ISSUE_ICSARA, actor=Actor.SEA, asserts=("icsara_rounds_left",)),
    ),
    Rule(r"^Adenda( complementaria)?$", step(Event.FILE_ADENDA, actor=Actor.TITULAR)),
    Rule(
        r"^Informe consolidado de la evaluaci.n de impacto ambiental \(ICE\)$", step(Event.ISSUE_ICE, actor=Actor.SEA)
    ),
    Rule(r"^Resoluci.n de Calificaci.n Ambiental \(RCA\)$", QUALIFY),
    # Citizen participation (PAC)
    Rule(
        r"^Solicitud de inicio de PAC (persona natural|grupo de personas naturales)$",
        step(Event.REQUEST_PAC, actor=Actor.CITIZEN),
    ),
    Rule(r"^Resoluci.n que Resuelve Solicitud de Inicio de PAC$", OPEN_PAC),
    Rule(r"^Resoluci.n de NO Inicio de PAC$", Skip("SEA declined to open a PAC: nothing opens")),
    Rule(r"^Oficio (de )?env.o de (DIA|EIA) a (PAC|participaci.n ciudadana)$", {"dia": FORWARDS, "eia": OPEN_PAC}),
    Rule(
        r"^Resoluci.n de apertura de PAC por modificaciones sustantivas a la EIA$",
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
    Rule(r"^Anexo Participaci.n Ciudadana$", INSIDE_ACT),
    Rule(
        r"^(Observaci.n|Observacion|Actividad de PAC$|Informe de actividad$|Estrategia PAC$|Notificaci.n de documento$)",
        Skip("a PAC observation, activity or notice"),
        scope="pac",
    ),
    # Indigenous consultation (PCPI): only the start and end resolutions move the case.
    Rule(
        r"^Resoluci.n de Inicio de Consulta Ind.gena$",
        step(Event.OPEN_PCPI, actor=Actor.SEA, asserts=("indigenous_directly_affected",), opens="pcpi"),
    ),
    Rule(r"^Resoluci.n de T.rmino de la Consulta$", step(Event.CLOSE_PCPI, actor=Actor.SEA, closes="pcpi")),
    Rule(r"^Carta solicitud de PCPI$", FORWARDS),
    Rule(r"^Resoluci.n de Ampliaci.n del Proceso de Consulta Ind.gena$", CLOCK, scope="pcpi"),
    Rule(
        r"^(Acta|Carta |Respuesta a |Lista de Asistencia$|Listado de Asist|Otros Documentos: |Protocolo de Acuerdo Final$"
        r"|Oficio a CONADI$|Informe Final de PCPI$|Reuniones Preliminares$|Publicaci.n extracto Diario"
        r"|Resoluci.n de no inclusi.n al PCPI$|Resoluci.n que rectifica y complementa )",
        Skip("a letter, minute, notice or agreement inside the consultation"),
        scope="pcpi",
    ),
    # Art. 86 meetings with indigenous groups (GHPPI)
    Rule(
        r"^Informe Final Reuniones con GHPPI$",
        step(Event.HOLD_INDIGENOUS_MEETINGS, actor=Actor.SEA, asserts=("indigenous_land_nearby",)),
    ),
    Rule(r"^(Acta |Minuta General de Planificaci.n de Actividades$)", MEETINGS, scope="ghppi"),
    # Withdrawal
    Rule(r"^Carta solicitud de desistimiento$", step(Event.WITHDRAW, actor=Actor.TITULAR)),
    Rule(r"^Resoluci.n de desistimiento$", Skip("SEA records the withdrawal the titular's letter made")),
    # Appeals: reclamación (Ley 19.300 arts. 20, 29)
    Rule(
        r"^Recurso de reclamaci.n$",
        Step(
            (Event.FILE_RECLAMACION,),
            Actor.CITIZEN,
            if_admitted=frozenset({"actor_has_standing", "within_reclamacion_period"}),
        ),
        scope="appeal",
        appeal_kind="Reclamaci",
    ),
    Rule(
        r"^Acuerdo Comit. de Ministros$",
        step(Event.REJECT_RECLAMACION, actor=Actor.MINISTERS),
        scope="appeal",
        appeal_kind=r"Reclamaci.*\(Rechazado\)",
    ),
    Rule(r"^Acuerdo Comit. de Ministros$", NO_OUTCOME, scope="appeal", appeal_kind="Reclamaci"),
    Rule(ADMITS.pattern, Skip("SEA admits the reclamación; its standing and period then hold"), scope="appeal"),
    Rule(
        r"^(Acta N.\s?\d|Convocatoria a sesi.n |Desistimiento$|Informe del OAECCA$|Notificaci.n Diario Oficial$"
        r"|Oficio solicita informe |Resoluci.n final$"
        r"|Resoluci.n se pronuncia sobre presentaci.n que indica$)",
        INSIDE_ACT,
        scope="appeal",
        appeal_kind="Reclamaci",
    ),
    # Invalidación (Ley 19.880 art. 53; Recursos in the kernel): requested, opened, decided
    Rule(
        r"^Recurso de Invalidaci.n$",
        Step(
            (Event.REQUEST_INVALIDACION,),
            Actor.CITIZEN,
            if_admitted=frozenset({"actor_has_standing", "within_invalidacion_period"}),
        ),
        scope="appeal",
        appeal_kind=INVALIDACION_KIND,
    ),
    Rule(
        OPENS_INVALIDACION.pattern,
        step(Event.OPEN_INVALIDACION, actor=Actor.SEA),
        scope="appeal",
        appeal_kind=INVALIDACION_KIND,
    ),
    Rule(
        r"^Rechaza solicitud de invalidaci.n$",
        step(Event.REJECT_INVALIDACION, actor=Actor.SEA),
        scope="appeal",
        appeal_kind=INVALIDACION_KIND,
    ),
    Rule(
        r"^Resoluci.n rechaza recurso administrativo$",
        Skip("the same rejection, as the appeals tab records it"),
        scope="appeal",
        appeal_kind=INVALIDACION_KIND,
    ),
    Rule(
        r"^(Solicita lo que indica|Resuelve lo que Indica)$",
        Skip("a filing or a ruling inside the invalidación procedure"),
        scope="appeal",
        appeal_kind=INVALIDACION_KIND,
    ),
    # A "Recurso Administrativo": the record does not say which recurso it is
    Rule(
        r"^(Solicita lo que indica|Resuelve lo que Indica|Resoluci.n rechaza recurso administrativo)$",
        NO_RECURSO_KIND,
        scope="appeal",
        appeal_kind="Recurso Administrativo",
    ),
    # Reposición (Ley 19.880 art. 59): the 5 días run from the notification of the act it challenges,
    # and standing depends on who files; the record gives neither, so the filing is not judged (HIF-174)
    Rule(
        r"^Recurso de Reposici.n$",
        REPOSICION_NOT_JUDGED,
        scope="appeal",
        appeal_kind=".",  # also a reposición filed inside an invalidación
    ),
    Rule(
        r"^Resoluci.n rechaza recurso de reposici.n$",
        step(Event.REJECT_REPOSICION, actor=Actor.SEA),
        scope="appeal",
        appeal_kind=".",
    ),
    Rule(r"^Solicita lo que indica$", REPOSICION_NOT_JUDGED, scope="appeal", appeal_kind="Reposici"),
    Rule(
        r"^Resoluci.n rechaza recurso administrativo$",
        step(Event.REJECT_REPOSICION, actor=Actor.SEA),
        scope="appeal",
        appeal_kind="Reposici",
    ),
    Rule(
        r"^Resuelve lo que Indica$",
        Skip("a ruling on the reposición whose outcome the record does not give"),
        scope="appeal",
        appeal_kind="Reposici",
    ),
    Rule(r"^(Presentaci.n|Documento de Apoyo|Informe de Titular)$", INSIDE_ACT, scope="appeal"),
    # Index papers that do not move the case
    Rule(
        r"^(Notificaci.n de documento$|Oficio solicitud de evaluaci.n |Solicitud de evaluaci.n |Oficio de distribuci.n "
        r"|Oficio Reitera Solicitud de Pronunciamiento$|Solicitud especial de pronunciamiento|Solicitud de visaci.n de ICE$"
        r"|Oficio env.o de RCA$|Solicitud de informe adicional$|Oficio entrega informe adicional$)",
        FORWARDS,
        scope="index",
    ),
    Rule(
        r"^(Invitaci.n a |Acta de (reuni.n|terreno)|Lista de Asistencia a Reuni.n$|Registro acta de Comit. T.cnico$"
        r"|Registro de Acta Comisi.n de Evaluaci.n$|Visaci.n de acta de )",
        MEETINGS,
        scope="index",
    ),
    Rule(
        r"^(Carta solicitud de extensi.n de suspensi.n de plazo$|Resoluci.n de Extensi.n de la Suspensi.n de Plazo$"
        r"|Resoluci.n de ampliaci.n de plazo$)",
        CLOCK,
        scope="index",
    ),
    Rule(
        r"^(Carta titular( RCA)?$|Carta de respuesta$|Documento (de apoyo|digital)$|Resoluci.n Exenta$"
        r"|Resoluci.n de rectificaci.n de documento DIA$)",
        INSIDE_ACT,
        scope="index",
    ),
)


def classify(doc: Doc, kind: str) -> Mapping:
    """The mapping of the first rule that covers this document, for a case of this kind."""
    for rule in RULES:
        if rule.applies(doc):
            return rule.mapping[kind] if isinstance(rule.mapping, dict) else rule.mapping
    raise UnmappedDocTypeError(doc)
