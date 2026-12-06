"""Database connection settings, shared by every backend.

Five variables: ``DB_HOST``, ``DB_PORT``, ``DB_NAME``, ``DB_USER``, ``DB_PASSWORD``. Locally they come
from the environment or ``.env``; in Docker they are container env vars (on ECS, parameters/secrets).
"""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="DB_", extra="ignore")

    host: str = "localhost"
    port: int = 5432
    name: str = "hif"
    user: str = "hif"
    password: SecretStr = SecretStr("")

    def url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.user,
            password=self.password.get_secret_value(),
            host=self.host,
            port=self.port,
            database=self.name,
        )


@lru_cache
def get_database_settings() -> DatabaseSettings:
    return DatabaseSettings()
