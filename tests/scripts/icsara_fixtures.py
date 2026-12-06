"""Synthetic ICSARA/oficio fixture text for the miner tests (HIF-85).

All fixture text is synthetic, written for these tests: no real PDF content, no real
people's names (the invented names below belong to nobody and exist only to prove they are
stripped). Layout mimics the e-SEIA ICSARA template: placeholder header, preamble carrying
the evaluator contact and the titular's representative, arabic chapters, consecutive
observation numbering, a numbered sub-item inside one observation, lettered bullets,
signature noise on every page, and two small-indent trailing observations.
"""

from pathlib import Path

ROUND1_TEXT = """<NUM_ICSARA>
<CIUDAD_FECHA_INFORME>


Informe Consolidado de Solicitud de Aclaraciones, Rectificaciones y/o Ampliaciones a la
Declaración de Impacto Ambiental del Proyecto "Proyecto Sintético Alfa"

Nombre del Titular      : Inventados SpA
Nombre              del
                        : Fabricio Nombre Inventado
Representante Legal
Dirección               : Calle Falsa 123

El presente Informe Consolidado contiene las observaciones generadas en virtud de la revisión.

Ante cualquier consulta comunicarse con Evaluadora Inventada Ficticia, dirección de correo
electrónico evaluadora.inventada@example.invalid, número telefónico 221234567

   1. Descripción de proyecto.

       1. Se solicita al Titular rectificar lo indicado en el numeral “1.5.1 Breve
          descripción del Proyecto”, presentado en el Capítulo 1 de la DIA, donde especifica
          una superficie útil construida sin sentido. Además, en la Tabla 1-4. Cuadro resumen
          de superficies del Proyecto, mostrada en el numeral 1.6.3 Superficie del Proyecto,
          del Capítulo 1 de la DIA, se indica otro valor.
                                                                       Firmado Digitalmente por Firmante Inventado Ficticio
                                                                       Fecha: 03-06-2024 23:47:46:803 UTC -04:00
                                                                       Razón:
                                                                       Lugar:

       2. En relación con la figura 1-4 Accesos al Proyecto, se solicita:
          a) Primero incluir el acceso norte.
          b) Segundo incluir el acceso sur.

     <footer1>
<QR> <footer2>
   2. Normativa Ambiental Aplicable

       3. Se solicita al Titular actualizar la normativa citada, puesto que la versión
          declarada se encuentra desactualizada, en contraste de lo expuesto en el numeral
          1.5.6 del Capítulo 1.

   3. Compromisos Voluntarios

       4. Se solicita al Titular incorporar un compromiso ambiental voluntario de educación.

   5.        Se solicita al Titular actualizar el resumen del Estudio que no
       exceda de treinta páginas.

   6.      En consideración a la extensión de la DIA, se solicita al Titular que, en el
       informe de respuesta (ADENDA), se señale la página en la cual se subsana cada
       observación.


                                       <FIRMA_DIREC>
                                 Directora Inventada Ficticia
                                       Director/a Regional
                                Servicio de Evaluación Ambiental
                                Región Metropolitana de Santiago

Distribución:
<DISTRIB_CC>
"""

# Round-2 style: arabic chapters, N.M numbering, deep sub-items folded into the parent,
# citations back to round-1 answers with reiterate/complement verbs.
ROUND2_TEXT = """<NUM_ICSARA>
<CIUDAD_FECHA_INFORME>

Informe Consolidado de Solicitud de Aclaraciones, Rectificaciones y/o Ampliaciones
Complementario a la Declaración de Impacto Ambiental del Proyecto "Proyecto Sintético Alfa"

Ante cualquier consulta comunicarse con Evaluadora Inventada Ficticia, dirección de correo
electrónico evaluadora.inventada@example.invalid, número telefónico 221234567.

1. Descripción de proyecto

1.1       Se indica al Titular que en la respuesta 1 de la Adenda, indica que rectificará lo
          declarado, por lo que se solicita complementar la respuesta con el detalle de las
          superficies.

1.2       Con relación a la respuesta 4 de la Adenda, se reitera al Titular la solicitud de
          uniformar la información a todos los capítulos.

2. Normativa Ambiental Aplicable

Aire

2.1       Respecto del cumplimiento de la normativa de emisiones, se solicita:

2.1.1     Ampliar la presentación estableciendo los medios de verificación.

2.1.2     Respecto de los sistemas de abatimiento, se solicita:

2.1.2.1   Ampliar la presentación incluyendo las fichas técnicas de los sistemas.

          Para validar las firmas de este documento usted debe ingresar a la siguiente url
          https://validador.sea.gob.cl/validar/9999999999

10. Participación Ciudadana

10.1      En relación con la respuesta 2 del Informe de Anexo PAC de la Adenda, se solicita
          al Titular complementar la respuesta de manera autocontenida.
"""

# Round-2 style B: roman-numeral chapters, consecutive observation numbering across
# chapters, decimal sub-items, thematic subheadings (EDCSCL01/SCALA complementario style).
ROMAN_ROUND2_TEXT = """<NUM_ICSARA>

Informe Consolidado de Solicitud de Aclaraciones, Rectificaciones y/o Ampliaciones
Complementario a la Declaración de Impacto Ambiental del Proyecto "Proyecto Sintético Beta"

I. Descripción de proyecto
General
    1.   Se reitera la observación 2 del ICSARA, respecto de presentar un plano a escala
       adecuada con la ubicación de cada fotografía.
    2. En el plano adjunto en el Anexo A-02 de la Adenda, el bloque E se encuentra dividido
       en 3 partes, se solicita aclarar.
II. Normativa de carácter ambiental aplicable
General
     3. En la forma de cumplimiento del D.S. inventado, se solicita ampliar y detallar la
        forma que dará cumplimiento durante la fase de operación.
"""

# Per-chapter N.M. numbering with trailing periods and flush-left items (SCL02 style).
PERCHAPTER_TEXT = """<NUM_ICSARA>

Informe Consolidado de Solicitud de Aclaraciones, Rectificaciones y/o Ampliaciones a la
Declaración de Impacto Ambiental del Proyecto "Proyecto Sintético Gamma"

1. Descripción de proyecto


Descripción y alcances del proyecto


    1.1. Se solicita al Titular aclarar la relación del proyecto en evaluación con el
         proyecto contiguo, señalado en el punto 1.9.9.1 de la DIA.

1.2. En la Respuesta 1.7 de la Adenda el Titular declara una superficie distinta.

2. Normativa de carácter ambiental aplicable

    2.1. Se solicita actualizar la normativa citada en el Capítulo 6.

4. Fichas

    4.1. Se solicita corregir la ficha resumen de la fase de operación.
"""

MANIFEST = """# grupo evaluación
1 ¦ 100 ¦ 2024-13-1-1 ¦ Declaración de impacto ambiental (DIA) ¦ Inventados SpA ¦ Servicio Evaluación Ambiental ¦ 11/04/2024 10:00:00 ¦ documento:1
37 ¦ 101 ¦ 2024-13-1-37 ¦ Informe consolidado de solicitud de aclaraciones, rectificaciones y/o ampliaciones a la DIA (ICSARA) ¦ Servicio Evaluación Ambiental Región Metropolitana ¦ Inventados SpA ¦ 03/06/2024 18:00:00 ¦ documento:37
89 ¦ 102 ¦ 2024-13-1-89 ¦ Informe consolidado complementario de solicitud de aclaraciones, rectificaciones o ampliaciones a la Adenda DIA ¦ Servicio Evaluación Ambiental Región Metropolitana ¦ Inventados SpA ¦ 16/12/2024 20:00:00 ¦ documento:89
"""


def write_data_dir(tmp_path: Path) -> Path:
    data_dir = tmp_path / "data"
    (data_dir / "manifests").mkdir(parents=True)
    (data_dir / "manifests" / "9999999999.txt").write_text(MANIFEST, encoding="utf-8")
    eval_dir = data_dir / "docs" / "9999999999" / "evaluacion"
    (eval_dir / "037_Informe_consolidado_de_solicitud_de_aclaraciones_rectificaci").mkdir(parents=True)
    (eval_dir / "037_Informe_consolidado_de_solicitud_de_aclaraciones_rectificaci" / "fake.pdf").write_bytes(
        b"%PDF fake"
    )
    (eval_dir / "089_Informe_consolidado_complementario_de_solicitud_de_aclaracio").mkdir(parents=True)
    (eval_dir / "089_Informe_consolidado_complementario_de_solicitud_de_aclaracio" / "fake2.pdf").write_bytes(
        b"%PDF fake"
    )
    return data_dir


def fake_extractor(data_dir: Path, row: int) -> str | None:
    return {37: ROUND1_TEXT, 89: ROUND2_TEXT}.get(row)
