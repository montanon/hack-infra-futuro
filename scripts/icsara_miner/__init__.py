"""Offline miner: expediente ICSARA/oficio PDFs → problems artifacts (HIF-85).

Batch only, never imported by runtime code (ADR-0025): ``parse`` holds the pure-text
parsing, ``attribution`` the agency inference, ``mine`` the orchestration. The CLI entry
point is ``scripts/mine_icsaras.py``.
"""
