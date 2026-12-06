/* Slide "benchmark": our own replay of real expedientes through the Lean-verified SEIA kernel
   (`uv run python -m scripts.seia_replay.replay`, run 2026-12-06, output in evidence/replay-2026-12-06.txt).
   `accepted` and `rejected` are the real documents that changed the case; `skipped` are documents that do
   not (forwards, minutes) and are not counted. ID in sources.md: B1. Strict JSON after the `=`. */
Pitch.data.benchmark = {
  "run": "2026-12-06",
  "cases": [
    {"id": "2143763121", "name_es": "Cerrillos Data Center", "accepted": 63, "rejected": 20, "skipped": 39, "final_es": "RCA favorable", "real_es": "RCA favorable", "match": true},
    {"id": "2161802015", "name_es": "Datacenter ST5", "accepted": 51, "rejected": 18, "skipped": 47, "final_es": "Evaluación de la adenda", "real_es": "RCA favorable", "match": false},
    {"id": "2152236746", "name_es": "Data Center EDCSCL11", "accepted": 28, "rejected": 0, "skipped": 12, "final_es": "Retirado", "real_es": "Retirado", "match": true}
  ]
};
