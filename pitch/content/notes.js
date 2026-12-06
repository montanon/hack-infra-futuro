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
        "¿Cuánto tarda Chile en decir sí o no a un proyecto?"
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
      "slotMs": 12000,
      "notes_es": [
        "Dominga, en Coquimbo, ingresó al SEIA en 2013. En 2017: rechazado.",
        "En 2021: aprobado.",
        "En 2023 y 2025: rechazado otra vez.",
        "Trece años después, sigue esperando."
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
    "cost": {
      "title_es": "Estamos perdiendo plata",
      "slotMs": 27000,
      "notes_es": [
        "Y no es la excepción: la ley da seis meses; en 2025 fueron más de dos años.",
        "Tres de cada cuatro, fuera de plazo.",
        "Hoy hay casi cien mil millones de dólares parados esperando aprobación: más de un cuarto del PIB. Y detrás hay personas, como la señora Juanita: vive al lado del futuro parque solar y lleva años sin saber qué va a pasar."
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
        "cost_kicker_es": "Inversión parada hoy, esperando aprobación ambiental",
        "cost_es": "US$ {wait} M",
        "cost_sub_es": "{n} proyectos · equivale a ≈ {pib} % del PIB de Chile",
        "foot_es": "Días: tiempo medio de un EIA en días corridos (USS, 2026); el plazo legal se suspende mientras se espera al titular. Inversión: proyectos en evaluación al 29-07-2026 (SEA, Cuenta Pública 2026); % del PIB: cálculo propio con el PIB 2025 (Banco Mundial).",
        "late_k_es": "Proyectos fuera de plazo"
      },
      "section_es": "El problema"
    },
    "solution": {
      "title_es": "Nuestra solución",
      "slotMs": 29000,
      "notes_es": [
        "Sin Territoria, el expediente va y viene entre todos: un ping-pong. Por eso hicimos Territoria, para que quien quiere construir en Chile pueda corregir su proyecto antes de entrar al SEIA, sin perder meses en idas y vueltas.",
        "Empresa, Estado y ciudadanía trabajan sobre un mismo expediente.",
        "Y un agente que conoce el SEIA lo revisa como lo haría el Estado: anticipa observaciones, guía las respuestas y muestra el estado del proyecto."
      ],
      "copy_es": {
        "subtitle_es": "El problema que resolvemos y cómo",
        "tag_es": "propuesta",
        "before_es": "Sin Territoria",
        "after_es": "Con Territoria",
        "before_cap_es": "Cada uno con su versión. El expediente va y viene.",
        "shared_es": "Un solo expediente, tres miradas",
        "agent_es": "Lo que hace el agente, antes de cada envío",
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
        ],
        "frase_es": "Hicimos Territoria para que quien quiere construir en Chile pueda corregir su proyecto antes de entrar al SEIA, sin perder meses en idas y vueltas."
      },
      "section_es": "La solución"
    },
    "jobs": {
      "title_es": "Proyectos que avanzan, beneficios que llegan",
      "slotMs": 13000,
      "notes_es": [
        "Proyectos que avanzan traen empleo: cuarenta mil de construcción y veintitrés mil permanentes esperan. Y también agua y energía a tiempo, y comunidades con respuesta."
      ],
      "section_es": "La solución",
      "copy_es": {
        "subtitle_es": "Empleos que hoy esperan · cada figura = 1.000 empleos",
        "build_es": "empleos de construcción",
        "oper_es": "empleos permanentes",
        "legend_es": "",
        "foot_es": "Proyección de la U. San Sebastián (USS, mayo 2026) si se aprobaran los proyectos atrasados. Es lo que espera, no lo que crea Territoria.",
        "more_es": [
          [
            "drop",
            "Agua a tiempo",
            "blue"
          ],
          [
            "bolt",
            "Energía a tiempo",
            "green"
          ],
          [
            "people",
            "Comunidades con respuesta",
            "yellow"
          ]
        ]
      }
    },
    "demo": {
      "title_es": "La plataforma hoy",
      "slotMs": 9000,
      "notes_es": [
        "No es una maqueta: es Territoria, con treinta mil proyectos reales del SEIA."
      ],
      "copy_es": {
        "subtitle_es": "Grabaciones de la aplicación real",
        "live_es": "La app, funcionando",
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
    "video": {
      "title_es": "Territoria funcionando",
      "slotMs": 28000,
      "notes_es": [
        "Así funciona, en la app real."
      ],
      "copy_es": {
        "tag_es": "Territoria, grabación de la aplicación real",
        "rate": 1
      },
      "section_es": "La solución"
    },
    "compare": {
      "title_es": "¿En qué nos diferenciamos?",
      "slotMs": 13000,
      "notes_es": [
        "¿La diferencia? Hoy, la empresa sabe qué corregir después de ingresar.",
        "Con Territoria, lo sabe antes.",
        "Y todos ven el mismo expediente. Sí: hasta la señora Juanita."
      ],
      "section_es": "Lo que nos diferencia",
      "copy_es": {
        "subtitle_es": "Lo que cambia para quien presenta un proyecto",
        "before_es": "Sin Territoria",
        "after_es": "Con Territoria",
        "rows_es": [
          [
            "¿Cuándo sabes qué corregir?",
            "Después de ingresar: {n} días en el caso que medimos",
            "Antes de ingresar, en menos de un minuto"
          ],
          [
            "¿Quién ve el expediente?",
            "Cada actor, su propia versión",
            "Todos, hasta la señora Juanita: el mismo expediente"
          ],
          [
            "¿Cuánto llevas en la evaluación?",
            "Lo calculas tú",
            "El agente te dice cuántos días llevas en la evaluación ambiental"
          ]
        ]
      }
    },
    "savings": {
      "title_es": "Qué sigue",
      "slotMs": 16000,
      "notes_es": [
        "¿Qué sigue? Llevarlo a todo el SEIA. La espera cuesta casi tres mil millones al año y dos de cada tres días el proyecto está suspendido. Si bajamos un trece por ciento esos días, Chile ahorra unos doscientos sesenta millones."
      ],
      "copy_es": {
        "subtitle_es": "Llevarlo a todo el SEIA: ahorro anual si logramos bajar un 13 % los días suspendidos",
        "tag_es": "cálculo propio",
        "formula_es": "Ahorro anual ≈ C × σ × q",
        "legend_es": [
          {"sym": "C", "label": "costo anual de los retrasos", "src": "USS, 2025"},
          {"sym": "σ", "label": "fracción del tiempo con el proyecto suspendido", "src": "e-SEIA, 2 expedientes"},
          {"sym": "q", "label": "reducción de los días suspendidos", "src": "supuesto"}
        ],
        "foot_es": "Fuente: cálculo propio con datos públicos (USS 2025 y e-SEIA). Es una estimación, no una promesa: si ninguna ronda desaparece, el ahorro es 0. Un piloto permitiría medirlo.",
        "per_year_es": "al año"
      },
      "section_es": "Qué sigue"
    },
    "close": {
      "title_es": "Cierre",
      "slotMs": 16000,
      "notes_es": [
        "Para terminar: hicimos Territoria para que quien quiere construir en Chile pueda corregir su proyecto antes de entrar al SEIA, sin perder meses en idas y vueltas. Y la señora Juanita, por fin, sabe qué va a pasar."
      ],
      "copy_es": {
        "main_es": "Corregir antes de entrar al SEIA,<br>sin meses de idas y vueltas.",
        "legal_es": "Lo que dice la ley",
        "legal_kind_es": "Plazo de un EIA",
        "legal_val_es": "≈ 6 meses",
        "dominga_kind_es": "Minería · La Higuera",
        "years_es": "años",
        "open_es": "y sigue",
        "source_es": "Cada hoja es un año en el SEIA, del ingreso a la decisión. Fuente: SEA (servicio de mapas del SEIA, dic 2026); Dominga: sources.md D11."
      }
    },
    "team": {
      "title_es": "El equipo",
      "slotMs": 8000,
      "notes_es": [
        "Somos un equipo de energía, informática y mecánica. ¿Quieres tu propio agente? Escríbenos. ¡Muchas gracias!"
      ],
      "copy_es": {
        "subtitle_es": "Energía, informática y mecánica",
        "people_es": [
          [
            "Ricardo Olalquiaga",
            "media/team/ricardo.jpg"
          ],
          [
            "Sebastián Montagna",
            "media/team/sebastian.jpg"
          ],
          [
            "Alonso Utreras",
            "media/team/alonso.jpg"
          ],
          [
            "Trinidad Valenzuela",
            "media/team/trinidad.jpg"
          ]
        ],
        "cta_es": "¿Quieres tu propio agente? Escríbenos.",
        "thanks_es": "¡Muchas gracias!"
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
