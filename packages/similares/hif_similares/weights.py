"""The scoring weight table for project matching (HIF-37 plan, decisions 12-13; ADR-0020).

Deterministic and explainable: every point of a candidate's score comes from one weight below,
and the reasons list names which weights fired. The exact-signal weights sum to ``MAX_SCORE``.
"""

TIPOLOGY_EXACT = 35  # same letra_tipologia, letter and number
TIPOLOGY_LETTER = 20  # same tipología letter, different number
SAME_COMUNA = 25
SAME_REGION = 15
PROXIMITY_NEAR = 25  # within 10 km of the subject's point — as telling as sharing the comuna (HIF-170)
PROXIMITY_MID = 20  # within 50 km — closer than merely sharing the region (HIF-170)
SAME_INSTRUMENT = 15  # same vía de evaluación (DIA / EIA)
SAME_STATUS = 10  # same estado de evaluación
SAME_OUTCOME_CLASS = 5  # both approved-class or both rejected-class
YEAR_CLOSE = 10  # presentación within one calendar year
YEAR_NEAR = 5  # presentación within three calendar years
COST_CLOSE = 5  # inversión within half an order of magnitude
COST_NEAR = 2  # inversión within one order of magnitude
MAX_SCORE = 100
