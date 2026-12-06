"""Score a DIA checker against an expediente's real ICSARA observations (HIF-25).

The gold set is a labelled CSV in the corpus (`gold.py`); a checker writes its findings as
JSON (`findings.py`); `score.py` matches them by document locator. Run:

    uv run python -m scripts.benchmark findings.json [--gold path/to/gold.csv]
"""
