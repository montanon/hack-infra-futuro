"""Write each app's OpenAPI schema to apps/<app>/web/openapi.json, the input of its frontend type generator.

CI regenerates these files and the types and fails on any diff, so a backend change that alters an
API cannot land without the frontend types that match it.
"""

import json
import sys
from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI

from citizen_api.main import create_app as create_citizen_app
from platform_api.main import create_app as create_platform_app

ROOT = Path(__file__).resolve().parents[1]
APPS: dict[str, Callable[[], FastAPI]] = {"platform": create_platform_app, "citizen": create_citizen_app}


def main() -> int:
    for name, create_app in APPS.items():
        out = ROOT / "apps" / name / "web" / "openapi.json"
        out.write_text(json.dumps(create_app().openapi(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
