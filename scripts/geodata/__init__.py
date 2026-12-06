"""Download Chile's open geodata (boundaries, census, water, environment, planning, hazards)
from the publishers' own servers into a folder the public repository never commits.

Entry point: `uv run python -m scripts.geodata_download`. What each source is and its traps:
the corpus topic `.agents/skills/corpus/geodata/`.
"""

import http.client
import zipfile

# What a broken source can raise: network and HTTP errors (OSError covers URLError and
# timeouts), bad JSON or KML (ValueError), a missing key in a server's answer (KeyError),
# a refused or malformed export (RuntimeError, BadZipFile), a cut connection (HTTPException).
SOURCE_ERRORS = (OSError, ValueError, KeyError, RuntimeError, http.client.HTTPException, zipfile.BadZipFile)
