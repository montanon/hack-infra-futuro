"""Object-store settings, driven by environment variables so dev and prod differ only in env.

``OBJECT_STORE_KIND`` picks the adapter. It and every setting of the chosen kind are required, with no
defaults, so a deploy that forgets one fails at start instead of silently reaching a dev endpoint or bucket
(compose.yaml sets the dev values):

* ``s3`` (AWS): ``S3_BUCKET`` and ``S3_REGION``; credentials come from the default boto3 chain.
* ``s3-compatible`` (dev): ``S3_ENDPOINT_URL``, ``S3_BUCKET``, ``S3_REGION``; credentials from
  ``AWS_ACCESS_KEY_ID`` / ``AWS_SECRET_ACCESS_KEY`` through the same chain.
* ``memory``: tests only.
"""

from typing import Literal

import boto3
from botocore.config import Config
from pydantic_settings import BaseSettings, SettingsConfigDict

from hif_documents.storage import MemoryObjectStore, ObjectStore, S3ObjectStore

_CONFIG = SettingsConfigDict(env_file=".env", extra="ignore")

type ObjectStoreKind = Literal["s3", "s3-compatible", "memory"]


class _KindSelector(BaseSettings):
    model_config = _CONFIG

    object_store_kind: ObjectStoreKind


class S3Settings(BaseSettings):
    """AWS S3: the endpoint is the region's default."""

    model_config = _CONFIG

    object_store_kind: Literal["s3"] = "s3"
    s3_bucket: str
    s3_region: str


class S3CompatibleSettings(BaseSettings):
    """An S3-compatible server (RustFS in dev, values set in compose.yaml)."""

    model_config = _CONFIG

    object_store_kind: Literal["s3-compatible"] = "s3-compatible"
    s3_endpoint_url: str
    s3_bucket: str
    s3_region: str


class MemorySettings(BaseSettings):
    model_config = _CONFIG

    object_store_kind: Literal["memory"] = "memory"


type ObjectStoreSettings = S3Settings | S3CompatibleSettings | MemorySettings


def load_object_store_settings() -> ObjectStoreSettings:
    """Read ``OBJECT_STORE_KIND`` and build the matching settings; an unknown kind raises ValidationError."""
    match _KindSelector().object_store_kind:  # type: ignore[call-arg]  # the kind comes from the environment
        case "s3":
            return S3Settings()  # type: ignore[call-arg]  # required fields come from the environment
        case "s3-compatible":
            return S3CompatibleSettings()  # type: ignore[call-arg]  # required fields come from the environment
        case "memory":
            return MemorySettings()


def _client_config(*, path_style: bool) -> Config:
    # 'when_required' keeps boto3 from adding CRC checksums that S3-compatible servers may reject.
    return Config(
        signature_version="s3v4",
        request_checksum_calculation="when_required",
        response_checksum_validation="when_required",
        s3={"addressing_style": "path"} if path_style else {},
    )


def make_object_store(settings: ObjectStoreSettings) -> ObjectStore:
    """Build the store the given settings describe."""
    match settings:
        case MemorySettings():
            return MemoryObjectStore()
        case S3Settings():
            client = boto3.client("s3", region_name=settings.s3_region, config=_client_config(path_style=False))
            return S3ObjectStore(client, settings.s3_bucket)
        case S3CompatibleSettings():
            client = boto3.client(
                "s3",
                region_name=settings.s3_region,
                endpoint_url=settings.s3_endpoint_url,
                config=_client_config(path_style=True),
            )
            return S3ObjectStore(client, settings.s3_bucket)


def object_store_from_settings() -> ObjectStore:
    """Build the store the environment describes."""
    return make_object_store(load_object_store_settings())
