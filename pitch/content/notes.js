/* Presenter notes and on-slide Spanish copy, per scene. `notes_es` has one paragraph per beat
   (a beat is a pause point; the first paragraph is spoken before the first pause). `slotMs` is the
   narration budget, `copy_es` the text the scene prints. Numbers are never typed here: scenes read
   them from figures.js (IDs of sources.md).
   The story (3:00, presented by Trini): we are losing money (how much), people are waiting (why it
   matters), many actors share one expediente and it can be more efficient (how much).
   Strict JSON after the `=` (tests parse it). */
Pitch.data.notes = {
  "scenes": {
    "zoom": {
      "title_es": "Del mundo a Dominga",
      "slotMs": 8000,
      "notes_es": [
        "Este punto en la costa de Coquimbo es Dominga, un proyecto minero y portuario."
      ],
      "copy_es": {
        "kicker_es": "Proyecto",
        "place_es": "La Higuera, Región de Coquimbo, Chile",
        "source_es": "Ubicación: base de datos del SEA (e-SEIA)"
      }
    },
    "dominga": {
      "title_es": "Dominga: 13 años en el SEIA",
      "slotMs": 18000,
      "notes_es": [
        "Dominga ingresó al sistema de evaluación ambiental en 2013. Lleva trece años, con veintisiete organismos del Estado opinando y más de mil doscientas observaciones ciudadanas, y todavía no tiene una respuesta definitiva. Tiene para rato."
      ],
      "copy_es": {
        "subtitle_es": "Mina y puerto en La Higuera · cada página es un año desde el ingreso",
        "years_es": "en el SEIA, y sigue sin resolverse",
        "obs_es": "observaciones ciudadanas en la evaluación",
        "agencies_es": "organismos del Estado opinaron",
        "tag_es": "En disputa",
        "dispute_es": "Hoy sigue en disputa, con solicitudes de invalidación pendientes. Tiene para rato.",
        "source_es": "Fuentes: SEA, Ministerio del Medio Ambiente, La Tercera, CNN Chile (sources.md, D1 a D12)",
        "years_unit_es": "años"
      }
    },
    "seia-money": {
      "title_es": "Lo que está en juego",
      "slotMs": 16000,
      "notes_es": [
        "Y Dominga no es la excepción. En 2025 se aprobaron cuarenta y un mil millones de dólares en proyectos. Hoy esperan veredicto casi cien mil millones: más del doble, cerca del veintiocho por ciento del PIB."
      ],
      "copy_es": {
        "subtitle_es": "Inversión declarada de los proyectos que pasan por el SEIA",
        "approved_es": "Aprobado en 2025",
        "approved_sub_es": "{n} proyectos · récord desde 1993",
        "waiting_es": "Esperando veredicto hoy",
        "waiting_sub_es": "{n} proyectos en evaluación (jul 2026)",
        "equals_es": "Lo que espera equivale a",
        "gdp_es": "del PIB de un año (PIB 2025: US$ {gdp} M)",
        "own_es": "cálculo propio",
        "later_es": "Inversión que podría entrar a Chile, pero sigue esperando.",
        "foot_es": "Inversión (capex) declarada por los titulares. Fuentes: SEA (5 ene 2026); SEA, Cuenta Pública vía BioBioChile (30 jul 2026); PIB: Banco Mundial."
      }
    },
    "cost": {
      "title_es": "Estamos perdiendo plata",
      "slotMs": 24000,
      "notes_es": [
        "La ley da ciento veinte días hábiles para evaluar un estudio de impacto ambiental: unos seis meses. En 2025, en promedio, tomó setecientos noventa días. Más de dos años.",
        "Tres de cada cuatro proyectos están fuera de plazo.",
        "Y esa espera le cuesta a Chile entre mil trescientos y casi tres mil millones de dólares al año."
      ],
      "copy_es": {
        "subtitle_es": "Estudio de impacto ambiental (EIA): plazo legal contra tiempo real",
        "law_es": "Lo que dice la ley",
        "law_val_es": "{n} días hábiles",
        "law_sub_es": "≈ 6 meses",
        "real_es": "Lo que pasa en la realidad (2025)",
        "real_val_es": "{n} días",
        "real_sub_es": "más de 2 años",
        "late_es": "de los proyectos, <b>fuera de plazo</b>",
        "cost_kicker_es": "Costo de esperar, cada año",
        "cost_es": "US$ {lo} – {hi} M",
        "cost_sub_es": "Cerca del 0,9 % del PIB cada año, según la USS",
        "foot_es": "Tiempo medio de un EIA en días corridos (USS, 2026); el plazo legal se suspende mientras se espera al titular. Costo: U. de Chile (OTEI) y U. San Sebastián (USS), dos metodologías."
      }
    },
    "people": {
      "title_es": "Detrás de cada expediente, personas",
      "slotMs": 20000,
      "notes_es": [
        "Pero esto no es solo plata. Detrás de esos proyectos hay unos cuarenta mil empleos de construcción y veintitrés mil empleos permanentes esperando. Hay energía, agua e infraestructura que llegan tarde, y comunidades que esperan años una respuesta."
      ],
      "copy_es": {
        "build_es": "empleos de construcción",
        "oper_es": "empleos permanentes",
        "waiting_es": "esperando que sus proyectos se aprueben",
        "legend_es": "Cada figura = 1.000 empleos",
        "voices_es": "observaciones ciudadanas, solo en Dominga",
        "voices_sub_es": "Comunidades que quieren ser escuchadas a tiempo",
        "foot_es": "Proyección de la U. San Sebastián (USS, mayo 2026) si se aprobaran los proyectos atrasados. Observaciones: SEA, 2017."
      }
    },
    "seia-delay": {
      "title_es": "Muchos actores, un mismo expediente",
      "slotMs": 24000,
      "notes_es": [
        "¿Por qué tarda tanto? Porque en un mismo expediente participan muchos: el titular, el SEA, decenas de servicios públicos, la ciudadanía, el Comité de Ministros y los tribunales. Cada observación abre otra ronda. Dos de cada tres días, el expediente espera respuestas del titular. Y en un año se descartaron seiscientas sesenta observaciones que no correspondían."
      ],
      "copy_es": {
        "subtitle_es": "Titular · SEA · servicios públicos · ciudadanía · Comité de Ministros · tribunales",
        "loop_es": "otra ronda",
        "chips_es": [
          "Revisión previa del expediente",
          "Anticipar observaciones",
          "Respuestas guiadas",
          "Alertas de plazo",
          "Riesgo de reclamación",
          "Seguimiento del caso"
        ],
        "wait_kicker_es": "Tiempo perdido en idas y vueltas",
        "wait_big_es": "2 de cada 3",
        "wait_es": "de los días, el expediente espera respuestas del titular (2 expedientes de referencia)",
        "obs_kicker_es": "Trabajo que no suma",
        "obs_es": "observaciones descartadas por improcedentes",
        "obs_sub_es": "en {n} informes, en un año (may 2025 – may 2026)"
      }
    },
    "solution": {
      "title_es": "Una plataforma, tres miradas",
      "slotMs": 16000,
      "notes_es": [
        "Nuestra propuesta: una sola plataforma donde titular, Estado y ciudadanía ven el mismo expediente, con un agente que conoce el SEIA y recomienda en cada etapa: antes de ingresar, en cada ronda y antes de la decisión."
      ],
      "copy_es": {
        "subtitle_es": "Titular, Estado y ciudadanía sobre el mismo expediente, con ayuda en cada paso",
        "tag_es": "propuesta",
        "brackets_es": [
          "Antes de ingresar",
          "En cada ronda",
          "Antes de la decisión",
          "Si hay recurso"
        ],
        "caption_es": "Cada etapa recibe su recomendación antes de convertirse en una ronda más."
      }
    },
    "savings": {
      "title_es": "¿Cuánto más eficiente?",
      "slotMs": 16000,
      "notes_es": [
        "¿Cuánto más eficiente puede ser? Si una revisión a tiempo evita parte de esas rondas, estimamos un ahorro de doscientos sesenta millones de dólares al año, y hasta seiscientos ochenta si se revisa en cada ronda."
      ],
      "copy_es": {
        "subtitle_es": "Ahorro anual estimado, según cuántas rondas se evitan",
        "tag_es": "estimación",
        "head_es": "Hasta",
        "head_sub_es": "al año que se podrían evitar",
        "how_es": "Costo anual del retraso (US$ {c} M) × tiempo esperando al titular ({s} %) × rondas que una revisión evita",
        "foot_es": "Estimación propia con datos públicos: no es una promesa de ahorro. Un piloto permitiría medir cuántas rondas se evitan."
      }
    },
    "demo": {
      "title_es": "La plataforma hoy",
      "slotMs": 28000,
      "notes_es": [
        "Y no es una maqueta: se los mostramos funcionando."
      ],
      "copy_es": {
        "subtitle_es": "Grabaciones de la aplicación real",
        "live_es": "en vivo hoy",
        "ph_title_es": "Ahora, en vivo",
        "ph_sub_es": "La plataforma funcionando, con datos reales del SEIA",
        "slots_es": [
          {
            "name": "Mapa de proyectos",
            "what": "Los proyectos del SEIA, con filtros y la ficha de cada uno",
            "file": "mapa"
          },
          {
            "name": "Vista del titular",
            "what": "Su proyecto y las recomendaciones por etapa",
            "file": "titular"
          },
          {
            "name": "Vista ciudadana",
            "what": "Qué se evalúa cerca de mi casa",
            "file": "ciudadanos"
          },
          {
            "name": "Vista del evaluador",
            "what": "Los pasos que la ley permite en cada etapa",
            "file": "evaluador"
          }
        ]
      }
    },
    "close": {
      "title_es": "Cierre",
      "slotMs": 8000,
      "notes_es": [
        "Perdemos miles de millones al año, hay miles de empleos esperando y sabemos cómo hacerlo mejor. Hagámoslo juntos."
      ],
      "copy_es": {
        "lines_es": [
          "Perdemos hasta <b class='red'>US$ {hi} M</b> al año",
          "<b class='yellow'>{jobs}</b> empleos de construcción esperando",
          "Podemos evitar hasta <b class='green'>US$ {save} M</b> al año"
        ],
        "main_es": "Un expediente, tres miradas, menos espera."
      }
    },
    "sources": {
      "title_es": "Fuentes",
      "slotMs": 10000,
      "budget": false,
      "notes_es": [],
      "copy_es": {
        "subtitle_es": "Cada número del pitch, con su fuente (detalle en pitch/sources.md)"
      }
    }
  }
};
