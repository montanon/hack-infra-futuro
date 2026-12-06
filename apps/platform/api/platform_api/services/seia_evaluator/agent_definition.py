"""The agent definition (``SEIA_EVALUATOR_AGENT_DEFINITION.md``), the system prompt of every evaluator agent."""

from pathlib import Path

DEFINITION_PATH = Path(__file__).with_name("SEIA_EVALUATOR_AGENT_DEFINITION.md")


def load_agent_definition() -> str:
    """The agent definition (the system prompt), read from this package's folder."""
    return DEFINITION_PATH.read_text(encoding="utf-8")


AGENT_DEFINITION = load_agent_definition()
