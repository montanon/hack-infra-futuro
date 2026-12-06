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
        "Esto es Dominga, un proyecto minero y portuario en Coquimbo."
      ],
      "copy_es": {
        "kicker_es": "Proyecto",
        "place_es": "La Higuera, Región de Coquimbo, Chile",
        "source_es": "Ubicación: base de datos del SEA (e-SEIA)"
      },
      "section_es": "El problema"
    },
    "dominga": {
      "title_es": "Dominga: 13 años en el SEIA",
      "slotMs": 18000,
      "notes_es": [
        "Ingresó a evaluación ambiental en 2013. En 2017: rechazado.",
        "En 2021: aprobado.",
        "En 2023 y 2025: rechazado otra vez.",
        "Hoy sigue en disputa. Trece años, veintisiete organismos del Estado, mil doscientas observaciones ciudadanas. Y tiene para rato."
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
      },
      "section_es": "El problema"
    },
    "seia-money": {
      "title_es": "Lo que está en juego",
      "slotMs": 14000,
      "notes_es": [
        "Y hay mucho en juego. En 2025 se aprobaron cuarenta y un mil millones de dólares. Hoy esperan veredicto casi cien mil millones: cerca del veintiocho por ciento del PIB. Esa es la oportunidad."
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
      },
      "section_es": "La oportunidad"
    },
    "cost": {
      "title_es": "Estamos perdiendo plata",
      "slotMs": 20000,
      "notes_es": [
        "Dominga no es la excepción. La ley da unos seis meses para evaluar un estudio ambiental. En 2025 tomó, en promedio, setecientos noventa días.",
        "Tres de cada cuatro, fuera de plazo.",
        "Esa espera le cuesta a Chile entre mil trescientos y casi tres mil millones de dólares al año."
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
      },
      "section_es": "El problema"
    },
    "people": {
      "title_es": "Detrás de cada expediente, personas",
      "slotMs": 16000,
      "notes_es": [
        "Y no es solo plata. Hay cuarenta mil empleos de construcción y veintitrés mil permanentes esperando. Energía, agua e infraestructura que llegan tarde, y comunidades que esperan años una respuesta."
      ],
      "copy_es": {
        "build_es": "empleos de construcción",
        "oper_es": "empleos permanentes",
        "waiting_es": "esperando que sus proyectos se aprueben",
        "legend_es": "Cada figura = 1.000 empleos",
        "voices_es": "observaciones ciudadanas, solo en Dominga",
        "voices_sub_es": "Comunidades que quieren ser escuchadas a tiempo",
        "foot_es": "Proyección de la U. San Sebastián (USS, mayo 2026) si se aprobaran los proyectos atrasados. Observaciones: SEA, 2017."
      },
      "section_es": "El problema"
    },
    "seia-delay": {
      "title_es": "El expediente va y viene",
      "slotMs": 31000,
      "notes_es": [
        "¿Por qué tarda tanto? El titular ingresa su estudio al SEA.",
        "El SEA lo envía a decenas de servicios públicos y a la ciudadanía.",
        "Vuelven las observaciones, y el titular tiene que responder.",
        "Responde con una adenda… y empieza otra ronda.",
        "Si hay desacuerdo, llega al Comité de Ministros y a los tribunales.",
        "Dos de cada tres días, el expediente espera al titular. Y en un año se descartaron seiscientas sesenta observaciones improcedentes."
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
      },
      "section_es": "El problema"
    },
    "solution": {
      "title_es": "Nuestra solución",
      "slotMs": 24000,
      "notes_es": [
        "Hoy cada actor trabaja con su propia versión del expediente.",
        "Con Territoria, titular, Estado y ciudadanía trabajan sobre un mismo expediente.",
        "Y un agente que conoce el SEIA revisa el expediente antes de ingresarlo,",
        "anticipa las observaciones,",
        "guía las respuestas",
        "y avisa los plazos. Menos rondas, menos espera."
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
      },
      "section_es": "La solución"
    },
    "savings": {
      "title_es": "¿Cuánto más eficiente?",
      "slotMs": 20000,
      "notes_es": [
        "¿Cuánto se puede ahorrar? El retraso cuesta hasta tres mil millones al año, y dos de cada tres días se espera al titular.",
        "Si una revisión antes de ingresar evita el trece por ciento de esa espera, son doscientos sesenta millones al año.",
        "Revisando en cada ronda, hasta seiscientos ochenta."
      ],
      "copy_es": {
        "subtitle_es": "Cómo calculamos el ahorro anual, con datos públicos",
        "tag_es": "estimación",
        "foot_es": "Estimación propia con datos públicos, no una promesa: si ninguna ronda desaparece, el ahorro es 0. Un piloto permitiría medirlo.",
        "cost_k_es": "Costo del retraso, cada año",
        "sigma_k_es": "Del tiempo en evaluación, se espera al titular",
        "lost_k_es": "Se pierde esperando al titular",
        "per_year_es": "al año",
        "if_es": "Si Territoria evita parte de esa espera:",
        "q_es": "de la espera que se evita (estimación propia, a partir de expedientes reales)"
      },
      "section_es": "La solución"
    },
    "demo": {
      "title_es": "La plataforma hoy",
      "slotMs": 24000,
      "notes_es": [
        "No es una maqueta. Este es el mapa con los proyectos reales del SEIA. El titular ve qué le falta antes de ingresar; la ciudadanía, qué se evalúa cerca. Detrás, las reglas de la ley, programadas y verificadas."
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
      },
      "section_es": "La solución"
    },
    "close": {
      "title_es": "Cierre",
      "slotMs": 8000,
      "notes_es": [
        "Perdemos miles de millones y hay miles de empleos esperando. Con Territoria, el mismo proceso, más rápido."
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
