/* Every figure shown on a slide. Keys are the IDs of pitch/sources.md; scenes read them
   with Pitch.fig("N1"). Strict JSON after the `=` (tests parse it). */
Pitch.data.figures = {
  "N1": {"value": 41530, "unit": "US$ M", "count": 356, "label_es": "aprobados en 2025", "conf": "official", "calc": null},
  "N3": {"value": 99793, "unit": "US$ M", "count": 373, "label_es": "esperando veredicto hoy", "conf": "second-hand", "calc": null},
  "N4": {"value": 27.92, "unit": "% del PIB 2025", "label_es": "equivale a", "conf": "second-hand", "calc": {"num": "N3", "den": 357371, "scale": 100}},
  "N9": {"value": 25, "unit": "% del PIB", "label_es": "J.P. Morgan, feb 2026: lo que espera aprobación ambiental", "conf": "second-hand", "calc": null},
  "N6": {"value": 11.62, "unit": "% del PIB 2025", "label_es": "equivale a", "conf": "second-hand", "calc": {"num": "N1", "den": 357371, "scale": 100}},
  "T1": {"value": 120, "unit": "días hábiles", "label_es": "plazo legal de un EIA", "conf": "official", "calc": null},
  "T2": {"value": 790, "unit": "días corridos", "label_es": "tiempo medio de un EIA en 2025", "conf": "second-hand", "calc": null},
  "T8": {"value": 0.68, "unit": "fracción", "label_es": "del tiempo, esperando al titular", "conf": "official", "calc": null, "cases": [{"days": 253, "of": 368, "share": 0.69}, {"days": 497, "of": 744, "share": 0.67}]},
  "C1": {"value": 2960, "unit": "US$ M al año", "label_es": "costo de los retrasos, 2025", "conf": "second-hand", "calc": null},
  "C2": {"value": 1300, "unit": "US$ M al año", "label_es": "estimación más baja, 2025", "conf": "second-hand", "calc": null},
  "G4": {"value": null, "lat": -29.36283, "lon": -71.14452, "label_es": "Dominga", "conf": "official", "calc": null},
  "G5": {"value": null, "lat": -29.5116, "lon": -71.2015, "label_es": "La Higuera", "conf": "second-hand", "calc": null},
  "G2": {"value": null, "lat": -29.4942, "lon": -71.3268, "label_es": "Puerto (Totoralillo Norte)", "conf": "second-hand", "calc": null},
  "D1": {"value": null, "date": "2013-09-13", "label_es": "ingreso del EIA", "conf": "official", "calc": null},
  "A1": {"value": 30002, "unit": "proyectos", "eia": 1594, "dia": 28408, "label_es": "proyectos del SEIA en la plataforma", "conf": "official", "calc": null},
  "D2": {"value": 1231, "unit": "observaciones", "agencies": 27, "label_es": "observaciones ciudadanas", "conf": "official", "calc": null},
  "D10": {"value": 2500, "unit": "US$ M", "label_es": "inversión al ingreso", "conf": "second-hand", "calc": null},
  "D11": {"value": 13.2, "unit": "años", "rejections": 3, "asOf": "2026-12-06", "label_es": "desde el ingreso", "conf": "second-hand", "calc": {"from": "D1", "to": "2026-12-06"}},
  "T6": {"value": 77, "unit": "% de los proyectos", "label_es": "fuera del plazo legal, 2025", "conf": "second-hand", "calc": null},
  "T10": {"value": 660, "unit": "observaciones", "reports": 120, "label_es": "observaciones descartadas por improcedentes en un año", "conf": "second-hand", "calc": null},
  "C5": {"value": 40000, "unit": "empleos", "operation": 23000, "label_es": "empleos esperando: construcción y operación", "conf": "second-hand", "calc": null}
};
