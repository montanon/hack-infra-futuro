"""Write the backend's OpenAPI schema to web/openapi.json, the input of the frontend type generator.

CI regenerates both files and fails on any diff, so a backend change that alters the API
cannot land without the frontend types that match it.
"""

import json
import sys
from pathlib import Path

from app.main import create_app

OUT = Path(__file__).resolve().parents[1] / "web" / "openapi.json"


def main() -> int:
    schema = create_app().openapi()
    OUT.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(OUT.parents[1])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
