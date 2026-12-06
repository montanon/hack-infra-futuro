/* Dominga: dated events for slide 2. `src` is the ID in pitch/sources.md; `kind` sets the colour,
   `side` and `cx` place the card (stage px).
   Strict JSON after the `=` (tests parse it). */
Pitch.data.dominga = {
  "filed": "2013-09-13",
  "asOf": "2026-12-06",
  "events": [
    {"id": "ingreso", "side": "up", "cx": 270, "date": "2013-09-13", "kind": "filed", "short_es": "13 sep 2013", "text_es": "Se ingresa el EIA", "src": "D1"},
    {"id": "coeva17", "side": "down", "cx": 480, "date": "2017-03-09", "kind": "reject", "short_es": "9 mar 2017", "text_es": "La Coeva de Coquimbo rechaza", "src": "D2"},
    {"id": "comite17", "side": "up", "cx": 630, "w": 380, "date": "2017-08-21", "kind": "reject", "short_es": "21 ago 2017", "text_es": "El Comité de Ministros confirma (3 a 2)", "src": "D3", "committee": true},
    {"id": "tribunal21", "side": "down", "cx": 880, "date": "2021-04-16", "kind": "court", "short_es": "16 abr 2021", "text_es": "El tribunal da la razón a la empresa", "src": "D4"},
    {"id": "coeva21", "side": "up", "cx": 1000, "date": "2021-08-11", "kind": "approve", "short_es": "11 ago 2021", "text_es": "La Coeva aprueba (11 a 1)", "src": "D5"},
    {"id": "comite23", "side": "down", "cx": 1260, "date": "2023-01-18", "kind": "reject", "short_es": "18 ene 2023", "text_es": "El Comité de Ministros rechaza", "src": "D6", "committee": true},
    {"id": "tribunal24", "side": "up", "cx": 1360, "date": "2024-12-09", "kind": "court", "short_es": "9 dic 2024", "text_es": "El tribunal anula esa decisión", "src": "D7"},
    {"id": "comite25", "side": "down", "cx": 1620, "date": "2025-01-08", "kind": "reject", "short_es": "8 ene 2025", "text_es": "El Comité rechaza otra vez", "src": "D8", "committee": true},
    {"id": "disputa", "side": "up", "cx": 1740, "date": "2026-12-06", "kind": "dispute", "short_es": "hoy", "text_es": "Rechazo vigente; la empresa lo disputa", "src": "D12"}
  ]
};
