"""Text normalisation shared by every adapter that matches names across sources."""

import re
import unicodedata

_NOT_ALNUM = re.compile(r"[^0-9a-z]+")


def name_key(name: str) -> str:
    """The form names are matched on: accents and marks dropped (ñ to n), lower case, and every run of
    other characters one space. ``"Los Ángeles"`` and ``"LOS ANGELES"`` give ``"los angeles"``;
    ``"O'Higgins"`` gives ``"o higgins"``. The comuna table's ``name_key`` holds it, and the comuna
    aliases use the same function."""
    decomposed = unicodedata.normalize("NFKD", name)
    unmarked = "".join(c for c in decomposed if not unicodedata.combining(c))
    return _NOT_ALNUM.sub(" ", unmarked.lower()).strip()
