"""The demo's object-store check: the first step of ``make demo-up`` (HIF-164).

    uv run python -m scripts.object_store_check

The titular's uploads go to the object store. With none configured, the API answers 503
("almacenamiento no configurado"). The in-memory store loses every upload when the API restarts. So
the demo needs a real store: ``OBJECT_STORE_KIND=s3-compatible``, the RustFS container from compose.yaml
(HIF-104). This check exits 1, before anything is built, when the store is missing, in memory, or can't be
reached. It names the settings involved and never prints their values.

The probe reads a key that doesn't exist. Any answer from the server passes, including a 404, which S3 also
gives for a missing bucket; compose's ``s3-init`` creates the bucket.
"""

import sys
from collections.abc import Callable

from botocore.exceptions import BotoCoreError, ClientError
from pydantic import ValidationError

from hif_documents.settings import (
    MemorySettings,
    ObjectStoreSettings,
    load_object_store_settings,
    make_object_store,
)
from hif_documents.storage import ObjectNotFoundError, ObjectStore

PROBE = "demo-check/probe"  # never written
HOW = (
    "the demo uses OBJECT_STORE_KIND=s3-compatible with the RustFS container: `docker compose up -d s3 s3-init`, "
    "then set OBJECT_STORE_KIND=s3-compatible, S3_ENDPOINT_URL (http://127.0.0.1:9000), S3_BUCKET, S3_REGION, "
    "AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY in .env (values in compose.yaml)"
)


def problems(
    load: Callable[[], ObjectStoreSettings] = load_object_store_settings,
    store_for: Callable[[ObjectStoreSettings], ObjectStore] = make_object_store,
) -> list[str]:
    """What stops the demo's uploads; empty when the store is configured and answers."""
    try:
        settings = load()
    except ValidationError as error:
        names = sorted({str(e["loc"][0]).upper() for e in error.errors() if e["loc"]})
        return [f"no object store configured: {', '.join(names) or 'OBJECT_STORE_KIND'} unset or invalid"]
    if isinstance(settings, MemorySettings):
        return ["OBJECT_STORE_KIND=memory keeps uploads in the API process and loses them on restart"]
    try:
        store_for(settings).head(PROBE)
    except ObjectNotFoundError:
        return []
    except (ClientError, BotoCoreError) as error:
        return [f"the object store ({settings.object_store_kind}) does not answer: {type(error).__name__}"]
    return []


def main() -> int:
    found = problems()
    if found:
        for problem in found:
            print(f"FAIL {problem}", file=sys.stderr)
        print(f"object-store-check: {HOW}", file=sys.stderr)
        return 1
    print("ok   object store configured and answering")
    return 0


if __name__ == "__main__":
    sys.exit(main())
