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
      "slotMs": 5000,
      "notes_es": [
        "Esto es Dominga, un proyecto minero en Coquimbo."
      ],
      "copy_es": {
        "kicker_es": "Proyecto",
        "place_es": "La Higuera, Región de Coquimbo, Chile",
        "source_es": "Ubicación: base de datos del SEA (e-SEIA)"
      }
    },
    "dominga": {
      "title_es": "Dominga: 13 años en el SEIA",
      "slotMs": 13000,
      "notes_es": [
        "Ingresó a evaluación ambiental en 2013. Trece años, veintisiete organismos del Estado y más de mil doscientas observaciones ciudadanas después, sigue sin respuesta. Tiene para rato."
      ],
      "copy_es": {
        "subtitle_es": "Mina y puerto en La Higuera · cada hoja es un año en evaluación",
        "years_es": "en el SEIA, y sigue sin resolverse",
        "obs_es": "observaciones ciudadanas en la evaluación",
        "agencies_es": "organismos del Estado opinaron",
        "source_es": "Fuentes: SEA, Ministerio del Medio Ambiente, La Tercera, CNN Chile (sources.md, D1 a D12)",
        "years_unit_es": "años",
        "doc_es": "Estudio de Impacto Ambiental · Dominga",
        "today_es": "hoy",
        "rato_es": "Tiene para rato."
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
        "real_sub_es": "≈ {m} meses: más de 2 años",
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
      "title_es": "El expediente va y viene",
      "slotMs": 30000,
      "notes_es": [
        "¿Por qué tarda tanto? El titular ingresa su estudio al SEA, que lo envía a decenas de servicios públicos y a la ciudadanía.",
        "Vuelven las observaciones. El titular responde con una adenda, y empieza otra ronda. Dos de cada tres días, el expediente espera al titular.",
        "Y si hay desacuerdo, llega al Comité de Ministros y a los tribunales. En un año se descartaron seiscientas sesenta observaciones que no correspondían."
      ],
      "copy_es": {
        "subtitle_es": "Muchos actores trabajan sobre un mismo expediente",
        "scheme_es": "esquema simplificado",
        "center_es": "El expediente",
        "actors_es": [
          "Titular (empresa)",
          "SEA",
          "Servicios públicos",
          "Ciudadanía",
          "Comité de Ministros",
          "Tribunales"
        ],
        "steps_es": [
          "El titular ingresa su estudio al SEA",
          "El SEA consulta a decenas de servicios públicos y a la ciudadanía",
          "Vuelven las observaciones: el titular debe responder",
          "El titular responde (Adenda)… y empieza otra ronda",
          "Si hay desacuerdo: Comité de Ministros y tribunales"
        ],
        "days_es": "días en evaluación: promedio de un EIA en 2025",
        "wait_big_es": "2 de cada 3",
        "wait_es": "días, el expediente espera respuestas del titular (2 expedientes de referencia)",
        "obs_es": "observaciones descartadas por improcedentes en un año (may 2025 – may 2026)",
        "steps_title_es": "Cómo avanza un expediente",
        "done_es": "{n} de {m} completados",
        "now_es": "Ahora"
      }
    },
    "solution": {
      "title_es": "Nuestra solución",
      "slotMs": 24000,
      "notes_es": [
        "Hoy cada actor trabaja con su propia versión y el expediente va y viene.",
        "Con Territoria, titular, Estado y ciudadanía ven el mismo expediente en una sola plataforma.",
        "Y un agente que conoce el SEIA revisa antes de ingresar, anticipa observaciones, guía las respuestas y avisa los plazos. Menos rondas, menos espera."
      ],
      "copy_es": {
        "subtitle_es": "El problema que resolvemos y cómo",
        "tag_es": "propuesta",
        "before_es": "Hoy",
        "after_es": "Con Territoria",
        "before_cap_es": "Cada uno con su versión. El expediente va y viene.",
        "shared_es": "Un solo expediente, tres miradas",
        "agent_es": "Lo que hace el agente, antes de cada envío",
        "checks_es": [
          "Revisa el expediente antes de ingresarlo",
          "Anticipa las observaciones",
          "Guía las respuestas",
          "Avisa los plazos"
        ],
        "after_cap_es": "Menos rondas, menos espera.",
        "version_es": "versión {n}",
        "sat_es": [
          "Titular",
          "Estado",
          "Ciudadanía",
          "Agente SEIA"
        ],
        "who_es": [
          "Titular",
          "Estado",
          "Ciudadanía"
        ]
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
      "slotMs": 24000,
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
