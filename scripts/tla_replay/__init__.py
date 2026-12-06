"""Replay TLC behaviours of specs/seia_procedure through the generated SEIA kernel (HIF-21).

`simulate` runs TLC and writes the behaviours under tests/kernel/tla_behaviours/; `behaviours`
loads them; `mapping` names the kernel State, Event and Actor of each spec name; `replay`
derives the guard facts and steps the kernel through a behaviour.
"""
