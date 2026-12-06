/* Dominga: five milestones for slide 2 (shortened for the 3-minute cut; full list in sources.md D1-D12). `src` is the ID in pitch/sources.md; `kind` sets the stamp colour
   (the 2013 filing is the bottom of the pile, every other event is a stamp on the expediente).
   Strict JSON after the `=` (tests parse it). */
Pitch.data.dominga = {
  "filed": "2013-09-13",
  "asOf": "2026-12-06",
  "events": [
    {
      "id": "ingreso",
      "date": "2013-09-13",
      "kind": "filed",
      "short_es": "2013",
      "text_es": "Ingresa al SEIA",
      "src": "D1"
    },
    {
      "id": "coeva17",
      "date": "2017-03-09",
      "kind": "reject",
      "short_es": "2017",
      "text_es": "Rechazado",
      "src": "D2"
    },
    {
      "id": "coeva21",
      "date": "2021-08-11",
      "kind": "approve",
      "short_es": "2021",
      "text_es": "Aprobado",
      "src": "D5"
    },
    {
      "id": "comite23",
      "date": "2023-01-18",
      "kind": "reject",
      "short_es": "2023 y 2025",
      "text_es": "Rechazado otra vez",
      "src": "D6"
    },
    {
      "id": "disputa",
      "date": "2026-12-06",
      "kind": "dispute",
      "short_es": "Hoy",
      "text_es": "Sigue en disputa",
      "src": "D12"
    }
  ]
};
