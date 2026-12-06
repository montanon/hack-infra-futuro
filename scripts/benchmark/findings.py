"""The findings format a checker emits, and its validation.

    {
      "findings": [
        {
          "id": "f1",                              # unique within the file
          "refs": ["dia-cap1#1.5.1", "dia-form#Vida Útil"],
          "summary": "Useful life is 25 years in 1.5.1 and 33.5 in the form",
          "kind": "internal_contradiction"         # optional
        }
      ]
    }

`refs` (1 to MAX_REFS) use the gold set's locators: a document (`dia-cap<N>` for a DIA
chapter, `dia-form` for the e-SEIA form, `dia-anexo-<N.M>` for an annex), then `#` and a
section number, table, figure or form field (`dia-cap1#1.5.1`, `dia-cap1#Tabla 1-4`,
`dia-form#Vida Útil`). An annex may be cited alone (`dia-anexo-3.3`); a bare chapter matches
nothing. How refs are compared: `score.py`. `kind` is optional and not scored yet. Extra keys
are allowed and ignored.
"""

import json
from dataclasses import dataclass
from pathlib import Path

MAX_REFS = 5


class FindingsFormatError(ValueError):
    """The findings file does not follow the format above."""


@dataclass(frozen=True)
class Finding:
    id: str
    refs: tuple[str, ...]
    summary: str
    kind: str


def _text(value: object) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None


def _parse(index: int, raw: object) -> Finding:
    if not isinstance(raw, dict):
        raise FindingsFormatError(f"finding {index}: must be an object")
    fid = _text(raw.get("id"))
    if fid is None:
        raise FindingsFormatError(f"finding {index}: 'id' must be a non-empty string")
    refs = raw.get("refs")
    if not isinstance(refs, list) or not refs or any(_text(r) is None for r in refs):
        raise FindingsFormatError(f"finding {fid}: 'refs' must be a non-empty list of non-empty strings")
    if len(refs) > MAX_REFS:
        raise FindingsFormatError(f"finding {fid}: 'refs' may hold at most {MAX_REFS} locators")
    summary = _text(raw.get("summary"))
    if summary is None:
        raise FindingsFormatError(f"finding {fid}: 'summary' must be a non-empty string")
    kind = raw.get("kind", "")
    if not isinstance(kind, str):
        raise FindingsFormatError(f"finding {fid}: 'kind' must be a string")
    return Finding(fid, tuple(r.strip() for r in refs), summary, kind)


def load_findings(path: Path) -> list[Finding]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError as exc:
        raise FindingsFormatError(f"not UTF-8 text: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise FindingsFormatError(f"not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise FindingsFormatError("top level must be an object with a 'findings' list")
    items = data.get("findings")
    if not isinstance(items, list):
        raise FindingsFormatError("'findings' must be a list")
    findings = [_parse(i, raw) for i, raw in enumerate(items)]
    seen: set[str] = set()
    for f in findings:
        if f.id in seen:
            raise FindingsFormatError(f"duplicate finding id {f.id}")
        seen.add(f.id)
    return findings
