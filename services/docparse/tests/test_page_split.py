"""Splitting a paragraph that docling merged across a page break (ADR-0032). The documents are built by hand, with
spans recorded the way docling's reading order records them, so these run without models; they need docling."""

from typing import Any

import pytest

pytest.importorskip("docling")

from docling_core.types.doc.base import BoundingBox, Size
from docling_core.types.doc.common.reference import ProvenanceItem
from docling_core.types.doc.document import DoclingDocument
from docling_core.types.doc.labels import DocItemLabel

from hif_docparse.docling_engine import _split_across_pages

BOX = BoundingBox(l=10, t=10, r=100, b=20)


def prov(page_no: int, start: int, end: int) -> ProvenanceItem:
    return ProvenanceItem(page_no=page_no, bbox=BOX, charspan=(start, end))


def merged(first: str, rest: list[str], join: str = " ") -> tuple[str, list[ProvenanceItem]]:
    """The merged text and its provenance, as docling's ``_merge_elements`` builds them: each later span starts at
    the text's length plus one (it assumes a space) and is as long as the text that page added."""
    text, provs = first, [prov(1, 0, len(first))]
    for page, part in enumerate(rest, start=2):
        provs.append(prov(page, len(text) + 1, len(text) + 1 + len(part)))
        text = text[:-1] + part if join == "hyphen" else text + " " + part
    return text, provs


def document(pages: int) -> DoclingDocument:
    doc = DoclingDocument(name="t")
    for n in range(1, pages + 1):
        doc.add_page(page_no=n, size=Size(width=200, height=300))
    return doc


def by_page(doc: DoclingDocument, pages: int, export: str = "text") -> list[str]:
    method: Any = doc.export_to_text if export == "text" else doc.export_to_markdown
    return [method(page_no=n) for n in range(1, pages + 1)]


def test_a_paragraph_over_three_pages_gives_each_page_its_words() -> None:
    doc = document(3)
    text, provs = merged("El titular presenta", ["la DIA del proyecto", "en Antofagasta."])
    item = doc.add_text(label=DocItemLabel.TEXT, text=text, prov=provs[0])
    item.prov = provs
    _split_across_pages(doc)
    assert by_page(doc, 3) == ["El titular presenta", "la DIA del proyecto", "en Antofagasta."]
    assert [t.prov[0].charspan for t in doc.texts] == [(0, 19), (0, 19), (0, 15)]


def test_a_word_hyphenated_across_the_break_is_cut_where_the_page_ends() -> None:
    """docling drops the hyphen, so the recorded span is off by two; the split must still happen."""
    doc = document(2)
    text, provs = merged("cumple la normati-", ["va ambiental."], join="hyphen")
    assert text == "cumple la normativa ambiental."
    item = doc.add_text(label=DocItemLabel.TEXT, text=text, prov=provs[0])
    item.prov = provs
    _split_across_pages(doc)
    assert by_page(doc, 2) == ["cumple la normati", "va ambiental."]


def test_a_list_item_continued_on_the_next_page_is_not_a_new_entry() -> None:
    doc = document(2)
    group = doc.add_list_group()
    text, provs = merged("alpha", ["beta gamma"])
    item = doc.add_list_item(text=text, enumerated=True, parent=group, prov=provs[0])
    item.prov = provs
    doc.add_list_item(text="second", enumerated=True, parent=group, prov=prov(2, 0, 6))
    _split_across_pages(doc)
    first, second = by_page(doc, 2, export="markdown")
    assert first == "1. alpha"
    assert "beta gamma" in second
    assert "2. second" in second
    assert "2. beta" not in second


def test_a_heading_continued_on_the_next_page_is_not_a_second_heading() -> None:
    doc = document(2)
    text, provs = merged("Capitulo tres: descripcion", ["del area de influencia"])
    item = doc.add_heading(text=text, level=2, prov=provs[0])
    item.prov = provs
    _split_across_pages(doc)
    first, second = by_page(doc, 2, export="markdown")
    assert first == "### Capitulo tres: descripcion"  # docling writes level 2 as ###
    assert second == "del area de influencia"


def test_spans_that_do_not_fit_the_text_leave_the_item_alone() -> None:
    doc = document(2)
    item = doc.add_text(label=DocItemLabel.TEXT, text="corto", prov=prov(1, 0, 5))
    item.prov = [prov(1, 0, 5), prov(2, 6, 40)]
    _split_across_pages(doc)
    assert [t.text for t in doc.texts] == ["corto"]
