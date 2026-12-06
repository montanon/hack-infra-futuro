"""Agency attribution for ICSARA observations (HIF-85, method in seia/expediente-anatomy.md).

ICSARAs are written in the SEA's own voice: most observations do not say which agency
asked. Two extraction paths, both conservative:

1. **Explicit declaration**: the observation states the requirement is the body's
   ("a requerimiento de la/el …"). Only committed agency names (those containing an
   ``ORG_TOKENS`` token) survive, canonicalised with the same cut-at-first-separator rule
   as ``hif_similares.actors`` so a trailing official's name never leaks.
2. **Oficio cross-reference**: token overlap between the observation and the numbered
   requests of the expediente's pronouncement oficios. An agency is attributed only when
   its best item is strictly better than every other agency's and covers at least
   ``_MIN_OVERLAP`` of the item's content tokens. Ties and weak matches stay ``None`` —
   unattributable is a valid, declared answer, never a guess.
"""

import re
import unicodedata
from collections.abc import Sequence

from hif_similares.actors import ORG_TOKENS, _canonical_agency

_MIN_OVERLAP = 0.6
_MIN_ITEM_TOKENS = 4

# Frequent request-formula words that carry no discriminating content.
_STOPWORDS = frozenset(
    {
        "para",
        "solicita",
        "titular",
        "presentar",
        "debe",
        "debera",
        "senalar",
        "indicar",
        "respecto",
        "conforme",
        "anterior",
        "estimados",
        "atte",
        "atentamente",
        "lo anterior",
    }
)

_EXPLICIT_RE = re.compile(
    r"(?:a requerimiento de|por requerimiento de|requerido por|a solicitud de)\s+(?:la|el)\s+([^.,;]{3,60})",
    re.IGNORECASE,
)


def _tokens(text: str) -> set[str]:
    folded = unicodedata.normalize("NFKD", text)
    plain = "".join(ch for ch in folded if not unicodedata.combining(ch))
    words = re.findall(r"[a-z]{4,}", plain.lower())
    return {word for word in words if word not in _STOPWORDS}


def valid_agency(raw: str) -> str | None:
    """Canonical agency name if ``raw`` names a committed public body, else ``None``."""
    canonical = _canonical_agency(raw)
    if any(token in canonical for token in ORG_TOKENS):
        return canonical
    return None


def attribute_agency(obs_text: str, oficios: Sequence[tuple[str, Sequence[str]]]) -> str | None:
    """Attribute an observation to an agency; ``None`` when not attributable.

    ``oficios`` is ``(raw sender, numbered request items)`` per pronouncement letter of the
    same expediente. Explicit declarations win over overlap matching.
    """
    explicit = _EXPLICIT_RE.search(obs_text)
    if explicit is not None:
        agency = valid_agency(explicit.group(1))
        if agency is not None:
            return agency

    obs_tokens = _tokens(obs_text)
    if not obs_tokens:
        return None
    return _best_overlap_agency(obs_tokens, oficios)


def _best_overlap_agency(obs_tokens: set[str], oficios: Sequence[tuple[str, Sequence[str]]]) -> str | None:
    """Agency whose best oficio item strictly beats every other agency's, else ``None``."""
    best_score = 0.0
    best: set[str] = set()
    for raw_sender, items in oficios:
        agency = valid_agency(raw_sender)
        if agency is None:
            continue
        for item in items:
            item_tokens = _tokens(item)
            if len(item_tokens) < _MIN_ITEM_TOKENS:
                continue
            score = len(obs_tokens & item_tokens) / len(item_tokens)
            if score > best_score:
                best_score = score
                best = {agency}
            elif score == best_score:
                best.add(agency)
    if best_score >= _MIN_OVERLAP and len(best) == 1:
        return next(iter(best))
    return None
