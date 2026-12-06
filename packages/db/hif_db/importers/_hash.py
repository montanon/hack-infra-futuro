"""The content hash every adapter sets on its rows (the runner's contract, ``hif_db.importing``)."""

import hashlib
import json
from datetime import date
from decimal import Decimal
from typing import Any


def content_sha256(version: str, values: dict[str, Any]) -> str:
    """SHA-256 of the row's canonical values and the adapter's version, as sorted-key JSON. References
    to other rows go in by natural key; insert-only columns stay out."""
    canonical = json.dumps({"adapter_version": version, **values}, sort_keys=True, default=_plain, ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


def _plain(value: Any) -> str:
    if isinstance(value, date | Decimal):
        return str(value)
    raise TypeError(f"{type(value).__name__} has no canonical form for a content hash")
