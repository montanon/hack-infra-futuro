"""Formats docling has no backend for, turned into HTML that its HTML backend reads (ADR-0032, HIF-152).

- A signed e-SEIA act is an XML envelope: signers, issuer, attributes and an XML-DSig signature around the act
  itself, in ``Content/Documento``. Only the act is kept; nothing from the envelope reaches the output. The act
  is HTML in a CDATA block (most acts), or XML elements (oficios: header, addressee, body with the
  observations, signer, copies), rendered in document order. Its own text is kept as published (ADR-0024).
- KML, and KMZ (a zip holding one), keep their names, descriptions and data fields in document order, never
  coordinates or styles: the text is searchable, the geometry belongs to geodata.

Every XML document is parsed with ``defusedxml``: no DTD, no entities, no network.
"""

import html
import io
import re
import zipfile
import zlib
from pathlib import Path
from xml.etree.ElementTree import Element

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import ParseError, fromstring, iterparse

from hif_docparse.engine import UnparseableError

SEIA_NS = "http://www.e-seia.cl/seia/"
SUFFIXES = frozenset({".xml", ".kml", ".kmz"})
# The KML inside a KMZ, inflated: a zip-bomb bound. The largest in e-SEIA is 129 MiB, mostly coordinates; KML is
# streamed, so memory follows one placemark at a time, not the file.
_KML_MAX_BYTES = 160 * 1024 * 1024
_MAX_DEPTH = 64  # deeper nesting is not a real act or KML, and would exhaust the stack
_MARKUP = re.compile(r"</?[A-Za-z][^<>]*>")
# Whatever a broken file can raise while being read, beyond docparse's own errors: a corrupt deflate stream, a
# truncated member, an unknown encoding, nesting past the stack. Each is the file's fault: 400, never a 500.
_BROKEN = (zlib.error, EOFError, OSError, NotImplementedError, LookupError, UnicodeError, ValueError, RecursionError)


def as_html(path: Path) -> Path:
    """Write the HTML for an act, a KML or a KMZ next to ``path`` and return its path."""
    try:
        if path.suffix == ".xml":
            text = act_html(path.read_bytes())
        elif path.suffix == ".kml":
            text = kml_html(path.read_bytes())
        else:
            text = kml_html(kmz_kml(path))
    except UnparseableError:
        raise
    except _BROKEN as exc:
        raise UnparseableError(f"the file is damaged ({type(exc).__name__})") from exc
    target = path.with_name(f"{path.stem}.from{path.suffix.replace('.', '-')}.html")
    target.write_text(text, encoding="utf-8")
    return target


def act_html(data: bytes) -> str:
    """The act's own HTML, from ``Content/Documento``; nothing from the envelope around it."""
    root = _parse(data)
    if root.tag != f"{{{SEIA_NS}}}Document":
        raise UnparseableError("not a signed e-SEIA act")
    parts: list[str] = []
    for doc in root.iterfind(f"{{{SEIA_NS}}}Content/{{{SEIA_NS}}}Documento"):
        if doc.text and doc.text.strip():
            parts.append(doc.text)  # the act as HTML, in a CDATA block
        for child in doc:
            _act_element(child, depth=2, out=parts)
    if not any(part.strip() for part in parts):
        raise UnparseableError("the act has no content")
    return "<html><body>" + "\n".join(parts) + "</body></html>"


def _act_element(node: Element, depth: int, out: list[str]) -> None:
    """A section (an element with children) as a heading over its fields; a field as ``Label: value``."""
    if depth > _MAX_DEPTH:
        raise UnparseableError("the act is nested too deeply")
    label = html.escape(_words(_local(node.tag)))
    text = (node.text or "").strip()
    if len(node):
        out.append(f"<h{min(depth, 6)}>{label}</h{min(depth, 6)}>")
        if text:
            out.append(f"<div>{_as_html(text)}</div>")
        for child in node:
            _act_element(child, depth + 1, out)
    elif text:
        out.append(f"<p>{label}: {_as_html(text)}</p>")


def _as_html(text: str) -> str:
    """Text that holds markup stays HTML (fields and KML descriptions often do); anything else is escaped, so a
    "caudal <5 l/s" keeps its words. docling's HTML backend fetches nothing (its defaults), so markup is safe."""
    return text if _MARKUP.search(text) else html.escape(text)


def _words(name: str) -> str:
    """``ApellidoPaterno`` -> ``Apellido Paterno``: e-SEIA's element names as labels."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)


def kml_html(data: bytes) -> str:
    """Names as headings, descriptions as they are (often an attribute table), data fields as ``name: value``,
    in document order; never coordinates. Streamed: each element is dropped once read."""
    try:
        out = _kml_stream(data)
    except ParseError as exc:
        if "unbound prefix" not in str(exc):
            raise UnparseableError("the XML is malformed") from exc
        out = _kml_stream(_declare_prefixes(data, exc))
    if not out:
        raise UnparseableError("the KML has no names, descriptions or data")
    return "<html><body>" + "\n".join(out) + "</body></html>"


_HEADED = frozenset({"Document", "Folder", "Placemark"})


def _kml_stream(data: bytes) -> list[str]:
    out: list[str] = []
    open_: list[tuple[str, Element]] = []
    try:
        for event, elem in iterparse(io.BytesIO(data), events=("start", "end"), forbid_dtd=True):
            name = _local(elem.tag)
            if event == "start":
                open_.append((name, elem))
                if len(open_) > _MAX_DEPTH:
                    raise UnparseableError("the KML is nested too deeply")
                continue
            open_.pop()
            parent = open_[-1][0] if open_ else ""
            text = (elem.text or "").strip()
            if text and parent in _HEADED and name in {"name", "description"}:
                level = min(max(sum(n in _HEADED for n, _ in open_), 1), 6)
                out.append(
                    f"<h{level}>{html.escape(text)}</h{level}>" if name == "name" else f"<div>{_as_html(text)}</div>"
                )
            elif text and name == "value" and parent == "Data":
                out.append(f"<p>{html.escape(open_[-1][1].get('name') or '')}: {html.escape(text)}</p>")
            elif text and name == "SimpleData":
                out.append(f"<p>{html.escape(elem.get('name') or '')}: {html.escape(text)}</p>")
            elem.clear()  # read: drop its text and children, coordinates included
    except DefusedXmlException as exc:
        raise UnparseableError("the XML uses a DTD or entities") from exc
    return out


def kmz_kml(path: Path) -> bytes:
    """The KMZ's main KML: ``doc.kml`` when present, else the first ``.kml`` at the root."""
    try:
        with zipfile.ZipFile(path) as archive:
            kmls = [info for info in archive.infolist() if info.filename.lower().endswith(".kml")]
            main = sorted(kmls, key=lambda info: (info.filename != "doc.kml", "/" in info.filename, info.filename))
            if not main:
                raise UnparseableError("the KMZ holds no KML")
            if main[0].file_size > _KML_MAX_BYTES:
                raise UnparseableError("the KML inside the KMZ is too large")
            with archive.open(main[0]) as member:
                data = member.read(_KML_MAX_BYTES + 1)  # the declared size can lie
    except (zipfile.BadZipFile, RuntimeError) as exc:  # RuntimeError: an encrypted member
        raise UnparseableError("the KMZ is damaged or encrypted") from exc
    if len(data) > _KML_MAX_BYTES:
        raise UnparseableError("the KML inside the KMZ is too large")
    return data


def _parse(data: bytes) -> Element:
    try:
        root: Element = fromstring(data, forbid_dtd=True)
    except ParseError as exc:
        if "unbound prefix" not in str(exc):
            raise UnparseableError("the XML is malformed") from exc
        root = _parse(_declare_prefixes(data, exc))
    except DefusedXmlException as exc:
        raise UnparseableError("the XML uses a DTD or entities") from exc
    return root


def _declare_prefixes(data: bytes, error: ParseError) -> bytes:
    """Google Earth writes ``xsi:`` and ``gx:`` without declaring them: declare each prefix used but not declared
    on the root element, so the file can be parsed again."""
    used = set(re.findall(rb"[<\s/]([A-Za-z_][\w.-]*):[A-Za-z_]", data)) - {b"xmlns", b"http", b"https", b"xml"}
    missing = sorted(used - set(re.findall(rb"xmlns:([A-Za-z_][\w.-]*)=", data)))
    start = re.search(rb"<(?![?!])[A-Za-z_][\w.:-]*", data)
    if not missing or start is None:
        raise UnparseableError("the XML is malformed") from error
    declared = b"".join(b' xmlns:%s="urn:docparse:undeclared:%s"' % (prefix, prefix) for prefix in missing)
    return data[: start.end()] + declared + data[start.end() :]


def _local(tag: object) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""
