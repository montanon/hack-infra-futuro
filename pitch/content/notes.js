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
        "Les cuento dos historias: una real, y otra que todavía no pasa."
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
      "slotMs": 14000,
      "notes_es": [
        "La real: Dominga, en Coquimbo, ingresó al SEIA en 2013. En 2017: rechazado.",
        "En 2021: aprobado.",
        "En 2023 y 2025: rechazado otra vez.",
        "Trece años después, sigue esperando. Y tiene para rato."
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
        "Y Camila no está sola: casi cien mil millones de dólares esperan veredicto, cerca del veintiocho por ciento del PIB. Ahora imaginen que el expediente no tuviera que ir y venir."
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
      "slotMs": 18000,
      "notes_es": [
        "Y Dominga no es la excepción. La ley da seis meses para evaluar; en 2025 se tomó, en promedio, más de dos años.",
        "Tres de cada cuatro proyectos, fuera de plazo.",
        "Eso le cuesta a Chile hasta ocho millones de dólares cada día."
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
        "cost_sub_es": "≈ US$ {day} M cada día (cálculo propio con la cifra de la USS)",
        "foot_es": "Tiempo medio de un EIA en días corridos (USS, 2026); el plazo legal se suspende mientras se espera al titular. Costo: U. de Chile (OTEI) y U. San Sebastián (USS), dos metodologías."
      },
      "section_es": "El problema"
    },
    "people": {
      "title_es": "Detrás de cada expediente, personas",
      "slotMs": 10000,
      "notes_es": [
        "Y detrás de cada expediente hay personas: cuarenta mil empleos esperando, energía y agua que llegan tarde, comunidades sin respuesta."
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
      "slotMs": 25000,
      "notes_es": [
        "Ahora, la otra historia. Imaginen a Camila: quiere construir un parque solar.",
        "Ingresa su estudio al SEA.",
        "El SEA consulta a decenas de servicios y a la ciudadanía.",
        "Vuelven decenas de observaciones.",
        "Camila responde, y empieza otra ronda.",
        "Si alguien no está de acuerdo: Comité de Ministros y tribunales.",
        "Dos de cada tres días, su expediente espera. Es un ping-pong."
      ],
      "copy_es": {
        "subtitle_es": "Muchos actores trabajan sobre un mismo expediente",
        "scheme_es": "esquema simplificado",
        "center_es": "El expediente",
        "actors_es": [
          "Titular",
          "SEA",
          "Servicios públicos",
          "Ciudadanía",
          "Comité de Ministros",
          "Tribunales"
        ],
        "actors_desc_es": [
          "La empresa que quiere construir el proyecto",
          "Servicio de Evaluación Ambiental: conduce la evaluación",
          "DGA, SAG, Salud, municipios…: opinan desde su área",
          "Vecinos y organizaciones: hacen observaciones",
          "Ministros que resuelven los reclamos contra la decisión",
          "Tribunales Ambientales y Corte Suprema revisan la decisión"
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
      "slotMs": 20000,
      "notes_es": [
        "Hoy Camila, el SEA y los servicios trabajan cada uno con su versión.",
        "Con Territoria, todos trabajan sobre un mismo expediente.",
        "Y un agente que conoce el SEIA revisa antes de cada envío:",
        "anticipa observaciones,",
        "guía las respuestas",
        "y avisa los plazos."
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
      "slotMs": 11000,
      "notes_es": [
        "¿Cuánto puede ahorrar Chile? Con una revisión antes de ingresar, unos doscientos sesenta millones de dólares al año.",
        "Revisando en cada ronda, hasta seiscientos ochenta millones."
      ],
      "copy_es": {
        "subtitle_es": "Ahorro anual estimado si Territoria evita parte de la espera",
        "tag_es": "estimación",
        "foot_es": "Estimación propia con datos públicos, no una promesa: si ninguna ronda desaparece, el ahorro es 0. Un piloto permitiría medirlo.",
        "per_year_es": "al año"
      },
      "section_es": "La solución"
    },
    "demo": {
      "title_es": "La plataforma hoy",
      "slotMs": 24000,
      "notes_es": [
        "Y no es una maqueta: es Territoria, con los treinta mil proyectos reales del SEIA. Se los muestro en vivo."
      ],
      "copy_es": {
        "subtitle_es": "Grabaciones de la aplicación real",
        "live_es": "Ahora, en vivo",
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
        ],
        "wall_name_es": "territoria",
        "wall_stat_es": "proyectos reales del SEIA, en una sola plataforma",
        "title_note_es": "Capturas de la aplicación real"
      },
      "section_es": "La solución"
    },
    "platform": {
      "title_es": "Qué hace Territoria",
      "slotMs": 29000,
      "section_es": "La solución",
      "notes_es": [
        "Volvamos a Camila. En un caso real, el SEA tardó cincuenta y tres días en su primera ronda de observaciones. Nuestro agente entrega la suya en menos de un minuto.",
        "Anticipa una de cada cuatro observaciones del Estado, y cerca de la mitad de lo que dice coincide con una real. Por tres centavos.",
        "Camila llega al SEIA sabiendo antes parte de lo que le van a preguntar. Menos idas y vueltas."
      ],
      "copy_es": {
        "subtitle_es": "Nuestro agente, medido contra un expediente real del SEIA",
        "tag_es": "caso real",
        "sea_es": "SEA: del ingreso al primer ICSARA",
        "sea_val_es": "{n} días",
        "agent_es": "Agente Territoria: su versión del ICSARA",
        "agent_val_es": "< 1 minuto",
        "recall_es": "de las observaciones del Estado, anticipadas antes de presentar",
        "recall_big_es": "1 de cada 4",
        "recall_sub_es": "≈ {n} de {m} en promedio; hasta {b} en la mejor corrida",
        "prec_big_es": "≈ la mitad",
        "prec_es": "de sus observaciones coinciden con una observación real del SEA",
        "cost_big_es": "US$ 0,03",
        "cost_es": "por revisión",
        "foot_es": "Caso: Datacenter ST5 (DIA, 2024). Su primer ICSARA tuvo {obs} observaciones de {bodies} organismos. Es el caso con que desarrollamos el agente: falta medirlo en un caso nuevo."
      }
    },
    "close": {
      "title_es": "Cierre",
      "slotMs": 10000,
      "notes_es": [
        "Dominga lleva trece años. La historia de Camila todavía no se escribe, y puede ser distinta. Territoria: menos idas y vueltas."
      ],
      "copy_es": {
        "main_es": "Dominga lleva 13 años.<br>El próximo proyecto no tiene por qué.",
        "legal_es": "Lo que dice la ley",
        "legal_kind_es": "Plazo de un EIA",
        "legal_val_es": "≈ 6 meses",
        "dominga_kind_es": "Minería · La Higuera",
        "years_es": "años",
        "open_es": "y sigue",
        "source_es": "Cada hoja es un año en el SEIA, del ingreso a la decisión. Fuente: SEA (servicio de mapas del SEIA, dic 2026); Dominga: sources.md D11."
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
