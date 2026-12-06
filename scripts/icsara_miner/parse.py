"""Pure-text parsing of ICSARA PDFs already converted with ``pdftotext -layout`` (HIF-85).

Offline batch parsing only: never imported by runtime code (ADR-0025). The layouts seen in
the corpus differ per expediente and per round:

- consecutive observation numbering across chapters (ST5 round 1: 1..125),
- per-chapter ``N.M`` numbering with deeper sub-items folded into the parent (ST5 round 2,
  SCL02-SCL03; gold counts ``2.1`` as one observation and ``2.1.1``/``2.1.2.x`` as its
  sub-items),
- roman-numeral chapters with consecutive numbering (the EDCSCL01/SCALA complementarios).

Chapters are detected by a keyword match on their normalised title, by a roman numeral, or
— for arabic numerals — by being exactly the next sequential chapter number with a
title-like line. Everything else stays observation text. Personal data never enters here:
parsing starts at the first chapter (the preamble carries the evaluator contact and the
titular's representative) and stops at the signature/distribution block.
"""

import re
import unicodedata
from dataclasses import dataclass, field

# ── Noise ──────────────────────────────────────────────────────────────────────

_PLACEHOLDER_RE = re.compile(r"<[A-Za-z0-9_]+>")
_VALIDADOR_RE = re.compile(r"para validar las firmas|validador\.sea\.gob\.cl", re.IGNORECASE)
_SIGNATURE_RE = re.compile(r"^\s*firmado( digitalmente)? por", re.IGNORECASE)
_FECHA_RE = re.compile(r"^\s*fecha:\s*\d", re.IGNORECASE)
_RAZON_LUGAR_RE = re.compile(r"^\s*(raz[oó]n|lugar):\s*$")
_STOP_RE = re.compile(r"<firma_direc>|^distribuci[oó]n\s*:", re.IGNORECASE)
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def _is_noise(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return True
    if _VALIDADOR_RE.search(stripped) or _SIGNATURE_RE.match(stripped):
        return True
    if _FECHA_RE.match(stripped) or _RAZON_LUGAR_RE.match(stripped):
        return True
    # Lines that are only template placeholders (<NUM_ICSARA>, <footer1>, <QR> ...).
    return not _PLACEHOLDER_RE.sub("", stripped).strip()


# ── Normalisation and themes ───────────────────────────────────────────────────


def _normalise(text: str) -> str:
    folded = unicodedata.normalize("NFKD", text)
    plain = "".join(ch for ch in folded if not unicodedata.combining(ch))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", plain.lower()).split())


# Ordered: first matching rule wins. Titles are normalised (lowercase, no accents, no
# punctuation). Chapters without a counterpart in the HIF-37 enum map to ``otras``:
# ``participación ciudadana`` (no PAC theme exists) and ``planes evaluados
# estratégicamente``. ``Inicio de ejecución`` is part of the project description content
# (RSEIA art. 16 numeral), so it maps to ``descripcion_proyecto``.
_THEME_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("descripcion de proyecto", "inicio de ejecucion"), "descripcion_proyecto"),
    (("permisos ambientales sectoriales",), "pas"),
    (("normativa",), "normativa"),
    (("inexistencia", "efectos caracteristicas"), "art11"),
    (("contingencias",), "contingencias"),
    (("ficha resumen",), "ficha_resumen"),
    (("planes de desarrollo comunal",), "pladeco"),
    (("desarrollo regional",), "planes_regionales"),
    (("compatibilidad territorial",), "compatibilidad_territorial"),
    (("compromisos",), "compromisos_voluntarios"),
    (("participacion ciudadana", "otras consideraciones", "evaluados estrategicamente"), "otras"),
)


def theme_for_chapter(title: str) -> str:
    """Map an ICSARA chapter title to a HIF-37 theme slug; unknown titles are ``otras``."""
    normalised = _normalise(title)
    if normalised == "fichas":
        return "ficha_resumen"
    for needles, theme in _THEME_RULES:
        if any(needle in normalised for needle in needles):
            return theme
    return "otras"


_KNOWN_NEEDLES: tuple[str, ...] = (
    *(needle for needles, _ in _THEME_RULES for needle in needles),
    "fichas",
)


def _matches_known_chapter(title: str) -> bool:
    normalised = _normalise(title)
    return normalised == "fichas" or any(needle in normalised for needle in _KNOWN_NEEDLES)


# ── Structure parsing ──────────────────────────────────────────────────────────

_CHAPTER_RE = re.compile(r"^\s*(?P<num>\d{1,2}|[IVX]{1,5})\.\s+(?P<title>\S[^\n]*?)\s*$")
_NM_OBS_RE = re.compile(r"^\s*(?P<a>\d{1,2})\.(?P<b>\d{1,2})(?!\.\d)\.?\s+(?P<text>\S.*)$")
_INT_OBS_RE = re.compile(r"^\s*(?P<n>\d{1,3})\.\s+(?P<text>\S.*)$")

# Observation first lines almost always open with one of these; chapter titles never do.
_EXCLUDED_FIRST_WORDS = frozenset(
    {
        "se",
        "en",
        "respecto",
        "con",
        "segun",
        "referente",
        "ante",
        "el",
        "la",
        "los",
        "las",
        "por",
        "de",
        "a",
        "al",
        "para",
        "asimismo",
        "ademas",
    }
)
_MAX_TITLE_WORDS = 14

_ROMAN_VALUES = {"i": 1, "v": 5, "x": 10}


def _roman_to_int(numeral: str) -> int:
    total = 0
    prev = 0
    for ch in reversed(numeral.lower()):
        value = _ROMAN_VALUES.get(ch, 0)
        total += value if value >= prev else -value
        prev = max(prev, value)
    return total


def _title_like(title: str) -> bool:
    words = _normalise(title).split()
    if not words or len(words) > _MAX_TITLE_WORDS:
        return False
    return words[0] not in _EXCLUDED_FIRST_WORDS


def _accept_chapter(num: str, title: str) -> tuple[int, bool]:
    """Chapter number if the line is accepted as a chapter header, else ``(0, False)``."""
    if not _title_like(title):
        return 0, False
    if num.isdigit():
        # Arabic chapters are accepted only on a keyword match: numbered sub-items inside
        # observations ("5. Asimismo, este protocolo…") look exactly like a sequential
        # chapter otherwise (verified on ST5 round 1).
        if _matches_known_chapter(title):
            return int(num), True
        return 0, False
    return _roman_to_int(num), True


@dataclass(frozen=True)
class Observation:
    label: str  # as printed: "41" consecutive, or "2.1" per-chapter
    text: str


@dataclass(frozen=True)
class Chapter:
    number: int  # arabic value (roman numerals converted)
    title: str
    theme: str
    observations: tuple[Observation, ...]


@dataclass(frozen=True)
class ParsedIcsara:
    chapters: tuple[Chapter, ...]

    @property
    def observations(self) -> tuple[tuple[Chapter, Observation], ...]:
        return tuple((chapter, obs) for chapter in self.chapters for obs in chapter.observations)


@dataclass
class _ChapterBuilder:
    number: int
    title: str
    observations: list[tuple[str, list[str]]] = field(default_factory=list)


def _close(chapters: list[Chapter], builder: _ChapterBuilder) -> None:
    chapters.append(
        Chapter(
            number=builder.number,
            title=builder.title,
            theme=theme_for_chapter(builder.title),
            observations=tuple(Observation(label=label, text=" ".join(parts)) for label, parts in builder.observations),
        )
    )


class _Parser:
    """Line-by-line state machine behind :func:`parse_icsara_text`."""

    def __init__(self) -> None:
        self.chapters: list[Chapter] = []
        self.builder: _ChapterBuilder | None = None
        self.current: tuple[str, list[str]] | None = None
        self.mode: str | None = None  # "int" (consecutive) or "nm" (per-chapter N.M)
        self.expected_next = 1

    def flush_obs(self) -> None:
        if self.builder is not None and self.current is not None:
            self.builder.observations.append(self.current)
        self.current = None

    def close_chapter(self) -> None:
        if self.builder is not None:
            _close(self.chapters, self.builder)

    def _detect_mode(self, nm_match: re.Match[str] | None, int_match: re.Match[str] | None) -> None:
        if self.builder is None or self.mode is not None:
            return
        if nm_match is not None:
            self.mode = "nm"
        elif int_match is not None:
            self.mode = "int"

    def _take_int_observation(self, int_match: re.Match[str] | None) -> bool:
        # In consecutive mode the next expected number is always an observation, never a
        # chapter: observation first lines can contain chapter keywords (verified on ST5
        # round 1, observation 65), so the observation check comes first.
        if (
            self.mode != "int"
            or self.builder is None
            or int_match is None
            or int(int_match.group("n")) != self.expected_next
        ):
            return False
        self.flush_obs()
        self.current = (int_match.group("n"), [int_match.group("text")])
        self.expected_next += 1
        return True

    def _take_chapter(self, line: str) -> bool:
        match = _CHAPTER_RE.match(line)
        if match is None:
            return False
        number, accepted = _accept_chapter(match.group("num"), match.group("title"))
        if not accepted:
            return False
        self.flush_obs()
        self.close_chapter()
        self.builder = _ChapterBuilder(number=number, title=match.group("title"))
        return True

    def _take_nm_observation(self, nm_match: re.Match[str] | None) -> bool:
        if self.mode != "nm" or self.builder is None or nm_match is None:
            return False
        if int(nm_match.group("a")) != self.builder.number:
            return False
        self.flush_obs()
        self.current = (f"{nm_match.group('a')}.{nm_match.group('b')}", [nm_match.group("text")])
        return True

    def feed(self, line: str) -> None:
        nm_match = _NM_OBS_RE.match(line)
        int_match = _INT_OBS_RE.match(line)
        self._detect_mode(nm_match, int_match)
        if self._take_int_observation(int_match):
            return
        if self._take_chapter(line):
            return
        if self.builder is None:
            return  # preamble: titular, representative, evaluator contact — never parsed
        if self._take_nm_observation(nm_match):
            return
        if self.current is not None:
            self.current[1].append(line.strip())

    def finish(self) -> ParsedIcsara:
        self.flush_obs()
        self.close_chapter()
        return ParsedIcsara(chapters=tuple(self.chapters))


def parse_icsara_text(text: str) -> ParsedIcsara:
    """Parse ``pdftotext -layout`` output into chapters and observations."""
    parser = _Parser()
    for raw in text.splitlines():
        if _STOP_RE.search(raw):
            break
        clean = _PLACEHOLDER_RE.sub("", raw)
        if _is_noise(clean):
            continue
        parser.feed(clean)
    return parser.finish()


# ── Oficio items (attribution input) ───────────────────────────────────────────

_ITEM_START_RE = re.compile(r"^\s*(?:\d+\.[\d.]*|[a-z][).]|[•⎯-])\s+\S")
_MIN_ITEM_WORDS = 5


def split_oficio_items(text: str) -> list[str]:
    """Split a pronouncement oficio's text into its numbered requests.

    Numbered (``1.``, ``1.1``), lettered (``a)``) or bulleted items start a new request;
    anything before the first item (the letter head, with the signing official's name) is
    dropped. Items shorter than a few words are dropped as noise.
    """
    items: list[list[str]] = []
    for raw in text.splitlines():
        if _STOP_RE.search(raw):
            break
        clean = _PLACEHOLDER_RE.sub("", raw)
        if _is_noise(clean):
            continue
        if _ITEM_START_RE.match(clean):
            items.append([clean.strip()])
        elif items:
            items[-1].append(clean.strip())
    return [" ".join(parts) for parts in items if len(" ".join(parts).split()) >= _MIN_ITEM_WORDS]


# ── Summary sanitising ─────────────────────────────────────────────────────────

_SUMMARY_LIMIT = 300


def summarize(text: str) -> str:
    """First characters of the observation, flattened; e-mail addresses never survive."""
    flat = _EMAIL_RE.sub("[correo]", " ".join(text.split()))
    if len(flat) <= _SUMMARY_LIMIT:
        return flat
    return flat[:_SUMMARY_LIMIT].rsplit(" ", 1)[0] + "…"
