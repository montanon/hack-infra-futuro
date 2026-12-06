"""Per-observation feature extraction: kind heuristic, evidence refs, round citations.

Everything here reads one observation's own text and nothing else. What the text does
not state stays null — never invented (gold rule, gold-st5-icsara1.md).
"""

import re
from typing import NamedTuple

# ── Kind heuristics ────────────────────────────────────────────────────────────
# Conservative keyword extraction over the observation's own text, in the gold rule order
# (gold-st5-icsara1.md). What the ICSARA text does not state stays null: never invented.

_CONTRADICTION_RE = re.compile(r"en contraste d[ae] lo expuesto|contradice lo|inconsistencia", re.IGNORECASE)
_CROSS_CHAPTER_RE = re.compile(
    r"uniformar la informaci[oó]n|en otros cap[ií]tulos|distintos cap[ií]tulos", re.IGNORECASE
)
_MISSING_RE = re.compile(
    r"no se presenta|no incluye|no adjunt|no contiene|no vienen adjunt|no es posible observar", re.IGNORECASE
)
_OTHER_DEFECT_RE = re.compile(r"desactualizad|ilegible|no se puede leer", re.IGNORECASE)


def classify_kind(text: str) -> str | None:
    """Heuristic ``detect_kind`` from the observation text alone; ``None`` when unstated."""
    if _CONTRADICTION_RE.search(text):
        return "internal_contradiction"
    if _CROSS_CHAPTER_RE.search(text):
        return "cross_chapter_mismatch"
    if _MISSING_RE.search(text):
        return "missing_mandatory"
    if _OTHER_DEFECT_RE.search(text):
        return "other"
    return None


# ── Evidence references (gold format: ``<doc>#<locator>``) ─────────────────────

_NUMERAL_RE = re.compile(
    r"(?:numeral|punto|ac[aá]pite)\s*[“\"]?(\d+(?:\.\d+){1,3})(?!\s+de\s+la\s+adenda)", re.IGNORECASE
)
_TABLA_RE = re.compile(r"tabla\s*(\d+)-(\d+)", re.IGNORECASE)
_FIGURA_RE = re.compile(r"figura\s*(\d+)-(\d+)", re.IGNORECASE)
_ANEXO_ADENDA_RE = re.compile(r"anexo\s+(a-\d+)", re.IGNORECASE)
_ANEXO_DIA_RE = re.compile(r"anexo\s+(\d+\.\d+)")
_MAX_REFS = 8


def extract_evidence_refs(text: str) -> tuple[str, ...]:
    """DIA/Adenda locators the observation itself cites, in the gold ``doc#locator`` format."""
    refs: list[str] = []
    refs.extend(f"dia-cap{m.group(1).split('.')[0]}#{m.group(1)}" for m in _NUMERAL_RE.finditer(text))
    refs.extend(f"dia-cap{m.group(1)}#Tabla {m.group(1)}-{m.group(2)}" for m in _TABLA_RE.finditer(text))
    refs.extend(f"dia-cap{m.group(1)}#Figura {m.group(1)}-{m.group(2)}" for m in _FIGURA_RE.finditer(text))
    refs.extend(f"adenda1#Anexo {m.group(1)}" for m in _ANEXO_ADENDA_RE.finditer(text))
    refs.extend(f"dia-anexo-{m.group(1)}" for m in _ANEXO_DIA_RE.finditer(text))
    return tuple(dict.fromkeys(refs))[:_MAX_REFS]


# ── Round-2 citations back to round 1 ──────────────────────────────────────────

# "respuesta N de la Adenda", with optional sub-letter suffixes ("respuesta 52.f de la
# Adenda", "la respuesta 55 letra d)") and optional decimal labels ("respuesta 3.2" in
# per-chapter numbering). The trailing "de la Adenda" is not required: in a round-2 ICSARA
# every numbered answer is an Adenda answer unless it belongs to the PAC thread.
# Note: the suffix alternation stays flat (no nested group) because CPython's re parser
# miscounts parens when a nested optional group ends in an escaped `\)` (re.error at
# compile time).
_CITATION_ANSWER_RE = re.compile(
    r"respuesta\s+(\d+(?:\.\d+)?)(?:\s*[.,]\s*[a-z]\)?|\s*letra\s+[a-z]\s*\)?)?",
    re.IGNORECASE,
)
_CITATION_OBS_RE = re.compile(r"observaci[oó]n\s+(\d+)\s+del\s+icsara", re.IGNORECASE)
_CITATION_OBS_PAC_RE = re.compile(r"observaci[oó]n\s+(\d+)\s+del\s+informe\s+de\s+anexo\s+pac", re.IGNORECASE)
_PAC_TAIL_RE = re.compile(r"\s+del\s+informe\s+de\s+anexo\s+pac\b", re.IGNORECASE)
_REITERATE_RE = re.compile(r"\breiter", re.IGNORECASE)
_REFORMULATE_RE = re.compile(r"reformula", re.IGNORECASE)
_SENTENCE_WINDOW = 600


# A sentence end is a dot followed by whitespace and a capital/quote — except after short
# abbreviations ("Av. La Oración", "Res. Nº47/2013"), which never end a sentence. Naive
# ". " splitting cuts those and loses the outcome verb (ST5 obs 8.2: "se reitera" sits
# after "vialidades: Av. La Oración, calle Los Alerces…").
_DOT_RUN_RE = re.compile(r"\.\s+")
_TOKEN_BEFORE_DOT_RE = re.compile(r"([A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)[)\]]*$")
_MIN_TOKEN_LEN_BEFORE_DOT = 3  # shorter alpha tokens before a dot are abbreviations (Av., Res.)


def _is_sentence_end(text: str, dot_index: int) -> bool:
    after = text[dot_index + 1 :].lstrip()
    # Capitals/quotes start sentences; digits do too when the next line is a numbered
    # observation ("…superficies.\n\n1.2  Con relación…"). The dot itself always carries
    # trailing whitespace here, so decimals like "3.5" never reach this check.
    if not after or not (after[0].isupper() or after[0].isdigit() or after[0] in '"«('):
        return False
    token = _TOKEN_BEFORE_DOT_RE.search(text[:dot_index])
    return not (token is not None and len(token.group(1)) < _MIN_TOKEN_LEN_BEFORE_DOT)


def _sentence_around(text: str, start: int, end: int) -> str:
    left = 0
    for match in _DOT_RUN_RE.finditer(text, max(0, start - _SENTENCE_WINDOW), start):
        if _is_sentence_end(text, match.start()):
            left = match.end()
    right = len(text)
    for match in _DOT_RUN_RE.finditer(text, end, min(len(text), end + _SENTENCE_WINDOW)):
        if _is_sentence_end(text, match.start()):
            right = match.end()
            break
    return text[left:right]


class Citation(NamedTuple):
    label: str  # round-1 observation/answer number as written
    outcome: str  # strongest verb in the citing sentence
    pac: bool  # cites the citizen-observation thread ("Informe de Anexo PAC"), not round 1


def extract_citations(text: str) -> list[Citation]:
    """Every numbered-answer citation in round-2 text, PAC-thread ones flagged.

    The outcome is the strongest verb in the citing sentence (reiterated > reformulate >
    complement); a citation without a verb counts as ``complement`` — the mere re-citation
    means the answer was not accepted.
    """
    citations: list[Citation] = []
    for pattern, obs_pac in ((_CITATION_ANSWER_RE, False), (_CITATION_OBS_RE, False), (_CITATION_OBS_PAC_RE, True)):
        for match in pattern.finditer(text):
            sentence = _sentence_around(text, match.start(), match.end())
            if _REITERATE_RE.search(sentence):
                outcome = "reiterated"
            elif _REFORMULATE_RE.search(sentence):
                outcome = "reformulate"
            else:
                outcome = "complement"
            pac = obs_pac or (pattern is _CITATION_ANSWER_RE and _PAC_TAIL_RE.match(text, match.end()) is not None)
            citations.append(Citation(label=match.group(1), outcome=outcome, pac=pac))
    return citations


def extract_round1_citations(text: str) -> list[tuple[str, str]]:
    """``(round-1 label, outcome)`` pairs cited by round-2 text, PAC thread excluded.

    PAC-thread citations ("respuesta N del Informe de Anexo PAC") are dropped so
    citizen-observation threads are never attributed to round-1 problems.
    """
    return [(c.label, c.outcome) for c in extract_citations(text) if not c.pac]
