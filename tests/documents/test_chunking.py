"""The chunker: headings, heading paths, size bounds, overlap, page spans, skipped pages, determinism."""

import itertools

from hif_documents.chunking import chunk
from hif_documents.pages import SkippedPage, TextPage


def _paras(n: int, width: int = 300, tag: str = "p") -> str:
    return "\n\n".join(f"{tag}{i} " + "x" * width for i in range(n))


def test_empty_and_whitespace_give_no_chunks() -> None:
    assert chunk([]) == []
    assert chunk([TextPage(1, "  \n\n \n"), SkippedPage(2)]) == []


def test_short_text_is_one_chunk() -> None:
    [c] = chunk([TextPage(1, "Hola mundo\nsegunda línea")])
    assert (c.chunk_no, c.page_from, c.page_to, c.heading_path) == (0, 1, 1, ())
    assert c.text == "Hola mundo\nsegunda línea"
    assert not c.has_ocr


def test_heading_paths_follow_numbering() -> None:
    text = "\n".join(
        [
            "3 Descripción del proyecto",
            "texto tres",
            "3.1 Ubicación",
            "texto tres uno",
            "3.1.2 Coordenadas",
            "texto tres uno dos",
            "3.2 Obras",
            "texto tres dos",
            "4. Línea base",
            "texto cuatro",
        ]
    )
    paths = [c.heading_path for c in chunk([TextPage(1, text)])]
    assert paths == [
        ("3 Descripción del proyecto",),
        ("3 Descripción del proyecto", "3.1 Ubicación"),
        ("3 Descripción del proyecto", "3.1 Ubicación", "3.1.2 Coordenadas"),
        ("3 Descripción del proyecto", "3.2 Obras"),
        ("4. Línea base",),
    ]


def test_capitulo_and_anexo_start_a_new_top_level_accent_tolerant() -> None:
    text = "\n".join(
        [
            "1 Intro",
            "a",
            "1.1 Sub",
            "b",
            "CAPÍTULO 4",
            "c",
            "4.1 Algo",
            "d",
            "capitulo 5",
            "e",
            "ANEXO A",
            "f",
            "Anexo b",
            "g",
        ]
    )
    paths = [c.heading_path for c in chunk([TextPage(1, text)])]
    assert paths == [
        ("1 Intro",),
        ("1 Intro", "1.1 Sub"),
        ("CAPÍTULO 4",),
        ("CAPÍTULO 4", "4.1 Algo"),
        ("capitulo 5",),
        ("ANEXO A",),
        ("Anexo b",),
    ]


def test_numbers_and_lowercase_lines_are_not_headings() -> None:
    [c] = chunk([TextPage(1, "2024 fue un año\n12 casas en la zona\n3 de enero")])
    assert c.heading_path == ()


def test_size_bounds_and_overlap() -> None:
    chunks = chunk([TextPage(1, _paras(20))], target_chars=1000, overlap=100)
    assert len(chunks) > 1
    assert [c.chunk_no for c in chunks] == list(range(len(chunks)))
    for prev, cur in itertools.pairwise(chunks):
        assert cur.text.startswith(prev.text[-100:])
    assert all(len(c.text) <= 2000 for c in chunks)


def test_no_overlap_when_zero() -> None:
    chunks = chunk([TextPage(1, _paras(20))], target_chars=1000, overlap=0)
    assert all(len(c.text) <= 1000 for c in chunks)
    assert "".join(c.text.replace("\n\n", "") for c in chunks) == _paras(20).replace("\n\n", "")


def test_oversize_paragraph_is_split_within_bounds() -> None:
    chunks = chunk([TextPage(1, "y" * 10_000)], target_chars=500, overlap=50)
    assert len(chunks) > 10
    assert all(len(c.text) <= 1000 for c in chunks)


def test_chunks_do_not_cross_headings() -> None:
    text = "1 Uno\n" + _paras(4) + "\n2 Dos\nfin"
    chunks = chunk([TextPage(1, text)], target_chars=5000)
    assert [c.heading_path for c in chunks] == [("1 Uno",), ("2 Dos",)]
    assert chunks[1].text == "2 Dos\nfin"


def test_deterministic() -> None:
    pages: list[TextPage | SkippedPage] = [
        TextPage(1, _paras(10)),
        SkippedPage(2),
        TextPage(3, "3 Título\n" + _paras(10)),
    ]
    assert chunk(pages, target_chars=800) == chunk(pages, target_chars=800)


def test_page_span_across_pages() -> None:
    pages = [TextPage(1, "a" * 100), TextPage(2, "b" * 100), TextPage(3, "c" * 100)]
    [c] = chunk(pages)
    assert (c.page_from, c.page_to) == (1, 3)
    chunks = chunk([TextPage(1, _paras(3)), TextPage(2, _paras(3, tag="q"))], target_chars=700, overlap=0)
    assert chunks[0].page_from == 1
    assert chunks[-1].page_to == 2
    assert all(c.page_from <= c.page_to for c in chunks)


def test_skipped_pages_advance_numbering() -> None:
    pages: list[TextPage | SkippedPage] = [SkippedPage(1), TextPage(2, "uno"), SkippedPage(3), TextPage(4, "dos")]
    [c] = chunk(pages)
    assert (c.page_from, c.page_to) == (2, 4)
    [only] = chunk([SkippedPage(1), SkippedPage(2), TextPage(3, "tres")])
    assert (only.page_from, only.page_to) == (3, 3)


def test_invalid_parameters_raise() -> None:
    import pytest

    with pytest.raises(ValueError, match="target_chars"):
        chunk([TextPage(1, "x")], target_chars=100, overlap=100)


def test_markdown_headings_set_levels() -> None:
    text = "Introducción\ncuerpo\nMedio físico\ncuerpo dos\nAgua\ncuerpo tres\nOtro tema\nfin"
    md = "# Introducción\n\ncuerpo\n\n## Medio físico\n\n### Agua\n\n# Otro tema\n"
    paths = [c.heading_path for c in chunk([TextPage(1, text, md)])]
    assert paths == [
        ("Introducción",),
        ("Introducción", "Medio físico"),
        ("Introducción", "Medio físico", "Agua"),
        ("Otro tema",),
    ]


def test_without_markdown_plain_titles_are_not_headings() -> None:
    [c] = chunk([TextPage(1, "Introducción\ncuerpo")])
    assert c.heading_path == ()


def test_has_ocr_when_any_page_in_chunk_is_ocr() -> None:
    pages = [TextPage(1, "uno"), TextPage(2, "dos", ocr=True)]
    [c] = chunk(pages)
    assert c.has_ocr
    [c2] = chunk([TextPage(1, "uno"), TextPage(2, "dos")])
    assert not c2.has_ocr
    split = chunk([TextPage(1, "1 A\nuno"), TextPage(2, "2 B\ndos", ocr=True)])
    assert [c.has_ocr for c in split] == [False, True]
