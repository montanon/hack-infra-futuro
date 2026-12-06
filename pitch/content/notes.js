/* Presenter notes and on-slide Spanish copy, per scene. `notes_es` has one paragraph per beat
   (a beat is a pause point; the first paragraph is spoken before the first pause). `slotMs` is the
   narration budget, `copy_es` the text the scene prints. Numbers are never typed here: scenes read
   them from figures.js (IDs of sources.md).
   Strict JSON after the `=` (tests parse it). */
Pitch.data.notes = {
  "scenes": {
    "zoom": {
      "title_es": "Del mundo a Dominga", "slotMs": 14000,
      "notes_es": ["Un punto en la costa de Coquimbo, en La Higuera. Ahí está Dominga, un proyecto minero y portuario que lleva más de una década atrapado en el sistema de evaluación ambiental."],
      "copy_es": {"kicker_es": "Proyecto", "place_es": "La Higuera, Región de Coquimbo, Chile", "source_es": "Ubicación: base de datos del SEA (e-SEIA)"}
    },
    "dominga": {
      "title_es": "Dominga: 13 años de papeles", "slotMs": 28000,
      "notes_es": ["Dominga es una mina y un puerto de unos dos mil quinientos millones de dólares. Ingresó en 2013. Desde entonces, la comisión regional lo rechazó y luego lo aprobó, el Comité de Ministros lo rechazó tres veces y los tribunales anularon decisiones. Hoy sigue en disputa."],
      "copy_es": {
        "subtitle_es": "Mina y puerto en La Higuera · cada página es un año desde el ingreso",
        "years_es": "años desde el ingreso (dic 2026)", "rejections_es": "rechazos del Comité de Ministros",
        "obs_es": "observaciones ciudadanas en la evaluación", "usd_es": "millones de US$ de inversión al ingreso",
        "tag_es": "En disputa", "dispute_es": "Rechazado por el Comité de Ministros en 2025; la empresa sostiene que su aprobación de 2021 sigue vigente.",
        "source_es": "Fuentes: SEA, Ministerio del Medio Ambiente, La Tercera, CNN Chile (sources.md, D1 a D12)"
      }
    },
    "seia-money": {
      "title_es": "El SEIA en cifras", "slotMs": 22000,
      "notes_es": ["El SEIA mueve mucho dinero. En 2025 aprobó proyectos por más de cuarenta y un mil millones de dólares, un récord. Hoy esperan veredicto casi cien mil millones: cerca del 28 por ciento del PIB de un año, según nuestro cálculo, no una cifra oficial."],
      "copy_es": {
        "subtitle_es": "Inversión declarada de los proyectos que pasan por el SEIA",
        "equals_es": "equivale a", "gdp_es": "del PIB de un año (PIB 2025: US$ {gdp} M)", "own_es": "cálculo propio", "approx_es": "aprox. · ref. J.P. Morgan {pct} %",
        "approved_es": "Aprobado en 2025", "approved_sub_es": "{n} proyectos · récord desde 1993", "approved_src_es": "SEA, 5 ene 2026",
        "waiting_es": "En evaluación, julio 2026", "waiting_sub_es": "{n} proyectos esperando veredicto", "waiting_src_es": "SEA, Cuenta Pública (vía BioBioChile), 30 jul 2026",
        "foot_es": "Inversión (capex) declarada por los titulares, comparada con el PIB de un solo año. No es una participación oficial de la economía."
      }
    },
    "seia-delay": {
      "title_es": "Dónde se atasca", "slotMs": 22000,
      "notes_es": ["Pero el camino se atasca: los expedientes se acumulan en las rondas de observaciones.", "En dos casos reales, dos tercios del tiempo se fue esperando al titular. Y esperar cuesta entre 1.300 y 2.960 millones de dólares al año."],
      "copy_es": {
        "subtitle_es": "Cada observación abre otra ronda", "loop_es": "otra ronda",
        "chips_es": ["Revisión previa del expediente", "Anticipar observaciones", "Respuestas guiadas", "Alertas de plazo", "Riesgo de reclamación", "Seguimiento del caso"],
        "wait_kicker_es": "Tiempo suspendido", "wait_es": "del tiempo, el proyecto esperaba al titular (2 expedientes de referencia)",
        "cost_kicker_es": "Costo de los retrasos, por año", "cost_head_es": "Esperar cuesta entre US$ <b>{lo}</b> y <b>{hi}</b> M al año", "cost_lo_es": "U. de Chile (OTEI), año parcial", "cost_hi_es": "U. San Sebastián (USS)", "cost_note_es": "Dos estudios, dos metodologías: se muestra el rango."
      }
    },
    "solution": {
      "title_es": "Recomendaciones en cada etapa", "slotMs": 18000,
      "notes_es": ["Proponemos acompañar al titular en cada etapa: revisar el expediente antes de ingresarlo, anticipar observaciones, guiar las respuestas y alertar los plazos. Menos rondas, menos espera."],
      "copy_es": {"subtitle_es": "La misma ruta, con ayuda en cada paso", "tag_es": "propuesta", "brackets_es": ["Antes de ingresar", "En cada ronda", "Antes de la decisión", "Si hay recurso"], "caption_es": "Cada etapa recibe su recomendación antes de convertirse en una ronda más."}
    },
    "savings": {
      "title_es": "¿Cuánto se podría evitar?", "slotMs": 20000,
      "notes_es": ["¿Cuánto se podría evitar? Costo anual del retraso, por el tiempo que espera el titular, por la parte que una recomendación evita.", "Con una revisión previa, unos 260 millones al año; con revisiones en cada ronda, hasta 680. Es una estimación."],
      "copy_es": {
        "subtitle_es": "Un modelo explícito, con la fuente de cada insumo", "tag_es": "estimación",
        "c_es": "Costo anual de los retrasos de evaluación ambiental, 2025", "c_tag_es": "fuente: USS, 2026",
        "sigma_es": "Fracción del tiempo con el proyecto suspendido, esperando al titular", "sigma_tag_es": "fuente: e-SEIA · 2 expedientes",
        "q_es": "Fracción de esos días que una revisión previa evita", "q_tag_es": "supuesto propio · sin piloto",
        "bridge_es": "al año con el proyecto suspendido (C × σ)",
        "foot_es": "Estimación propia con datos públicos: no es un hallazgo ni una promesa de ahorro. Un piloto permitiría medir q."
      }
    },
    "benchmark": {
      "title_es": "¿Qué tan cerca de la realidad?", "slotMs": 18000,
      "notes_es": ["Reprodujimos tres expedientes reales, documento por documento, en nuestro motor verificado. Aceptó 142 de 180 movimientos reales, un 79 por ciento, y en dos de tres casos llegó al mismo resultado final. Lo que rechaza son recursos y solicitudes que aún no modelamos."],
      "copy_es": {
        "subtitle_es": "Expedientes reales del SEIA repetidos paso a paso en el kernel verificado",
        "ok_es": "el kernel acepta el paso real", "no_es": "aún no lo modelamos",
        "final_es": "Estado final:", "real_es": "real:",
        "sum_es": "de {n} pasos reales aceptados <b>({pct} %)</b>",
        "states_es": "El estado final coincide con el real en <b>{m} de {k}</b> expedientes.",
        "foot_es": "Medición propia sobre documentos públicos de e-SEIA, 6 dic 2026. Los rechazos son recursos, invalidaciones y solicitudes de participación ciudadana. Kimal-Lo Aguirre aún no se repite."
      }
    },
    "demo": {
      "title_es": "La plataforma hoy", "slotMs": 28000,
      "notes_es": ["Esto no es una maqueta: es la plataforma de hoy. El mapa de proyectos del SEIA, con filtros y la ficha de cada proyecto, incluido Dominga. Sobre esta base construimos las recomendaciones por expediente."],
      "copy_es": {
        "subtitle_es": "Grabaciones de la aplicación real", "live_es": "en vivo hoy",
        "ph_sub_es": "Aquí van los clips de la aplicación real", "ph_tag_es": "marcador de posición",
        "slots_es": [
          {"name": "Mapa de proyectos", "what": "Vuelo al proyecto, filtros y ficha", "file": "mapa"},
          {"name": "Vista del titular", "what": "Su proyecto y las recomendaciones por etapa", "file": "titular"},
          {"name": "Observaciones del ICSARA", "what": "Las observaciones y cómo responderlas", "file": "observaciones"},
          {"name": "Vista del evaluador", "what": "Movimientos permitidos del caso, con su fuente legal", "file": "evaluador"}
        ],
        "ph_where_es": "Dejar cada clip en <code>pitch/demos/clips/</code> (.mp4 y .webm) y registrarlo en <code>pitch/demos/manifest.js</code>. Con clips registrados, esta diapositiva los reproduce."
      }
    },
    "sources": {
      "title_es": "Fuentes", "slotMs": 10000, "budget": false,
      "notes_es": [],
      "copy_es": {"subtitle_es": "Cada número del pitch, con su fuente (detalle en pitch/sources.md)"}
    },
    "close": {
      "title_es": "Cierre", "slotMs": 8000,
      "notes_es": ["Esperar cuesta. Una recomendación a tiempo puede evitar parte de ese costo."],
      "copy_es": {
        "kicker_es": "Esperar cuesta entre US$ <b>{lo}</b> y <b>{hi}</b> M al año",
        "main_es": "Una recomendación a tiempo puede evitar parte de ese costo."
      }
    }
  }
};
