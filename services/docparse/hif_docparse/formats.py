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
import re
import zipfile
from pathlib import Path
from xml.etree.ElementTree import Element

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import ParseError, fromstring

from hif_docparse.engine import UnparseableError

SEIA_NS = "http://www.e-seia.cl/seia/"
SUFFIXES = frozenset({".xml", ".kml", ".kmz"})
_KML_MAX_BYTES = 256 * 1024 * 1024  # the KML inside a KMZ, uncompressed: a zip-bomb bound (e-SEIA has 129 MiB)


def as_html(path: Path) -> Path:
    """Write the HTML for an act, a KML or a KMZ next to ``path`` and return its path."""
    if path.suffix == ".xml":
        text = act_html(path.read_bytes())
    elif path.suffix == ".kml":
        text = kml_html(path.read_bytes())
    else:
        text = kml_html(kmz_kml(path))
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
    label = html.escape(_words(_local(node.tag)))
    text = (node.text or "").strip()
    if len(node):
        out.append(f"<h{min(depth, 6)}>{label}</h{min(depth, 6)}>")
        if text:
            out.append(f"<div>{text}</div>")
        for child in node:
            _act_element(child, depth + 1, out)
    elif text:
        value = text if "<" in text else html.escape(text)  # some fields hold HTML
        out.append(f"<p>{label}: {value}</p>")


def _words(name: str) -> str:
    """``ApellidoPaterno`` -> ``Apellido Paterno``: e-SEIA's element names as labels."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)


def kml_html(data: bytes) -> str:
    """Names as headings, descriptions as they are (often an attribute table), data fields as ``name: value``."""
    root = _parse(data)
    out: list[str] = []
    _kml_node(root, depth=1, out=out)
    if not out:
        raise UnparseableError("the KML has no names, descriptions or data")
    return "<html><body>" + "\n".join(out) + "</body></html>"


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
                return member.read(_KML_MAX_BYTES + 1)[:_KML_MAX_BYTES]
    except (zipfile.BadZipFile, RuntimeError) as exc:  # RuntimeError: an encrypted member
        raise UnparseableError("the KMZ is damaged or encrypted") from exc


def _parse(data: bytes) -> Element:
    try:
        root: Element = fromstring(data, forbid_dtd=True)
    except ParseError as exc:
        if "unbound prefix" not in str(exc):
            raise UnparseableError("the XML is malformed") from exc
        root = _parse_declaring_prefixes(data, exc)
    except DefusedXmlException as exc:
        raise UnparseableError("the XML uses a DTD or entities") from exc
    return root


def _parse_declaring_prefixes(data: bytes, error: ParseError) -> Element:
    """Google Earth writes ``xsi:`` and ``gx:`` attributes without declaring them: declare each prefix used but not
    declared on the root element, then parse again."""
    used = set(re.findall(rb"[<\s/]([A-Za-z_][\w.-]*):[A-Za-z_]", data)) - {b"xmlns", b"http", b"https", b"xml"}
    missing = sorted(used - set(re.findall(rb"xmlns:([A-Za-z_][\w.-]*)=", data)))
    start = re.search(rb"<(?![?!])[A-Za-z_][\w.:-]*", data)
    if not missing or start is None:
        raise UnparseableError("the XML is malformed") from error
    declared = b"".join(b' xmlns:%s="urn:docparse:undeclared:%s"' % (prefix, prefix) for prefix in missing)
    patched = data[: start.end()] + declared + data[start.end() :]
    try:
        root: Element = fromstring(patched, forbid_dtd=True)
    except (ParseError, DefusedXmlException) as exc:
        raise UnparseableError("the XML is malformed") from exc
    return root


def _local(tag: object) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


_CONTAINERS = frozenset({"kml", "Document", "Folder"})


def _kml_node(node: Element, depth: int, out: list[str]) -> None:
    kind = _local(node.tag)
    if kind in _CONTAINERS or kind == "Placemark":
        level = min(depth, 6)
        name = _child_text(node, "name")
        if name:
            out.append(f"<h{level}>{html.escape(name)}</h{level}>")
        description = _child_text(node, "description")
        if description:
            out.append(f"<div>{description}</div>")  # HTML by the KML spec; the HTML backend reads it as text
        for field, value in _data_fields(node):
            out.append(f"<p>{html.escape(field)}: {html.escape(value)}</p>")
        for child in node:
            if _local(child.tag) in _CONTAINERS or _local(child.tag) == "Placemark":
                _kml_node(child, depth + 1 if kind != "kml" else depth, out)


def _child_text(node: Element, name: str) -> str:
    for child in node:
        if _local(child.tag) == name and child.text and child.text.strip():
            return child.text.strip()
    return ""


def _data_fields(node: Element) -> list[tuple[str, str]]:
    """``ExtendedData``: ``Data`` (name and ``value``) and ``SchemaData/SimpleData`` (name and text)."""
    fields: list[tuple[str, str]] = []
    for extended in (child for child in node if _local(child.tag) == "ExtendedData"):
        for item in extended.iter():
            kind = _local(item.tag)
            if kind == "Data":
                value = _child_text(item, "value")
                label = item.get("name") or _child_text(item, "displayName")
                if value:
                    fields.append((label or "", value))
            elif kind == "SimpleData" and item.text and item.text.strip():
                fields.append((item.get("name") or "", item.text.strip()))
    return fields
