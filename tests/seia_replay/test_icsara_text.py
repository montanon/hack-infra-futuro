"""An ICSARA's text, as ``pdftotext -layout`` prints it, split into {observation number: text} by the
sequential numbering. The fixture is synthetic: it imitates the layout, never the SEA's words."""

from scripts.seia_replay.icsara_text import parse_observations

FF = "\f"

DOC = (
    "Informe consolidado de prueba\n"
    "Firmado por una persona de prueba\n"
    "\n"
    "     I.      Primer capítulo\n"
    "\n"
    "Tema uno\n"
    "1. Se pide al titular aclarar el punto uno,\n"
    "   que sigue en una segunda línea.\n"
    "\n"
    "          Además, se pide lo siguiente:\n"
    "\n"
    "      1. un elemento de una lista interna\n"
    "      2. otro elemento\n"
    "\n"
    "2.        Segunda observación con    espacios de diagramación\n"
    "          y que cruza de página\n"
    "Encabezado repetido\n"
    "Página 1 de 3\n"
    f"{FF}Encabezado repetido\n"
    "          para terminar aquí.\n"
    "\n"
    "3.\n"
    "4.Observación sin espacio tras el punto.\n"
    "\n"
    "     II.     Segundo capítulo\n"
    "\n"
    "5. Quinta observación con sublista:\n"
    "1. primero\n"
    "2. segundo\n"
    "Página 2 de 3\n"
    f"{FF}Encabezado repetido\n"
    "\n"
    "Tema dos\n"
    "6. Sexta y última.\n"
    "Página 3 de 3\n"
    f"{FF}"
)


def test_observations_split_by_the_next_expected_number() -> None:
    assert sorted(parse_observations(DOC)) == [1, 2, 3, 4, 5, 6]


def test_a_numbered_sub_list_stays_inside_its_observation() -> None:
    text = parse_observations(DOC)[1]
    assert text == (
        "Se pide al titular aclarar el punto uno, que sigue en una segunda línea.\n\n"
        "Además, se pide lo siguiente:\n\n"
        "1. un elemento de una lista interna 2. otro elemento"
    )


def test_layout_whitespace_collapses_and_page_furniture_is_dropped_across_a_page_break() -> None:
    assert parse_observations(DOC)[2] == (
        "Segunda observación con espacios de diagramación y que cruza de página para terminar aquí."
    )


def test_an_empty_entry_is_kept_empty() -> None:
    assert parse_observations(DOC)[3] == ""


def test_a_number_without_a_space_after_its_dot_still_starts_an_observation() -> None:
    assert parse_observations(DOC)[4] == "Observación sin espacio tras el punto."


def test_chapter_and_topic_headings_between_observations_are_not_observation_text() -> None:
    texts = parse_observations(DOC)
    assert texts[4] == "Observación sin espacio tras el punto."
    assert texts[5] == "Quinta observación con sublista: 1. primero 2. segundo"
    assert texts[6] == "Sexta y última."


def test_a_text_without_observations_gives_nothing() -> None:
    assert parse_observations("Sin observaciones.\n") == {}


def test_a_heading_right_after_a_page_break_is_not_observation_text() -> None:
    doc = f"1. Uno que sigue\n   en otra línea.\n{FF}Tema sin línea en blanco que lo separe.\n2. Dos.\n"
    assert parse_observations(doc) == {1: "Uno que sigue en otra línea.", 2: "Dos."}
