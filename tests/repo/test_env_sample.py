"""`.env.sample` names every variable the platform API's settings read (HIF-209), so a person who
copies it sees each knob, set or commented out, instead of finding it in the code."""

import re
from pathlib import Path
from types import ModuleType

import pytest
from pydantic_settings import BaseSettings

from platform_api import settings
from platform_api.services.notifications import settings as notify_settings

ROOT = Path(__file__).resolve().parents[2]


def _variables(module: ModuleType) -> set[str]:
    """The env variable of every field of each settings class defined in ``module``."""
    names: set[str] = set()
    for cls in vars(module).values():
        if not (isinstance(cls, type) and issubclass(cls, BaseSettings) and cls.__module__ == module.__name__):
            continue
        prefix = cls.model_config.get("env_prefix", "")
        if not prefix:
            continue  # an abstract base, such as ModelEndpointSettings: its subclasses carry the prefix
        for field_name, field in cls.model_fields.items():
            alias = field.validation_alias
            names.add(alias if isinstance(alias, str) else f"{prefix}{field_name}".upper())
    return names


@pytest.mark.parametrize("module", [settings, notify_settings], ids=lambda m: m.__name__)
def test_env_sample_lists_every_setting(module: ModuleType) -> None:
    listed = set(re.findall(r"\b[A-Z][A-Z0-9_]+\b", (ROOT / ".env.sample").read_text(encoding="utf-8")))
    assert _variables(module) - listed == set()
