/* Savings model of slide 6: Ahorro anual ≈ C × σ × q. Inputs and scenarios; the scene computes
   the results, tests/repo/test_pitch_deck.py recomputes them. Strict JSON after the `=`. */
Pitch.data.savings = {
  "C": {"fig": "C1", "src": "M1", "tag_es": "USS, 2025"},
  "sigma": {"value": 0.68, "src": "M2", "tag_es": "e-SEIA, 2 expedientes"},
  "scenarios": [
    {"id": "low", "q": 0, "src": "M5", "label_es": "ninguna ronda desaparece"},
    {"id": "base", "q": 0.13, "src": "M3", "label_es": "una revisión antes de ingresar"},
    {"id": "high", "q": 0.34, "src": "M4", "label_es": "revisión al ingresar y antes de cada Adenda"}
  ],
  "roundDownTo": 10,
  "expected": {"low": 0, "base": 260, "high": 680, "src": "M6"}
};
