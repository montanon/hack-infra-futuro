"""Delivery worker configuration (``NOTIFY_*``, plus ``RESEND_API_KEY``), from the environment or ``.env``.

With no Resend key, emails are written as ``.eml`` files to ``NOTIFY_OUTBOX_DIR``: a local run or a
demo never emails anyone by accident.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class NotifySettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="NOTIFY_", extra="ignore", populate_by_name=True)

    worker_enabled: bool = True
    interval_seconds: float = Field(default=20.0, gt=0)
    batch_size: int = Field(default=50, ge=1)
    from_email: str = "Territoria <notificaciones@territoria.hedgie.cl>"
    app_base_url: str = "http://localhost:5173"  # where the links in an email point
    outbox_dir: Path = Path("var/outbox")
    resend_api_key: SecretStr = Field(default=SecretStr(""), validation_alias="RESEND_API_KEY")

    @property
    def uses_resend(self) -> bool:
        return bool(self.resend_api_key.get_secret_value())


@lru_cache
def get_notify_settings() -> NotifySettings:
    return NotifySettings()
