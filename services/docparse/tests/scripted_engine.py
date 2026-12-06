"""A stand-in engine driven by the document itself: ``%SCRIPT:<action>`` in the bytes says what to do.

It runs in the service's real child process, so crashes, hangs and memory errors are real ones.
"""

import os
import re
import tempfile
import time
from pathlib import Path

from hif_docparse.engine import EngineOutput, PageRangeError, ParseOptions, UnparseableError
from hif_docparse.settings import Settings


class ScriptedEngine:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def fingerprint(self) -> dict[str, str]:
        return {"engine": "scripted", "pid": str(os.getpid())}

    def warm(self) -> None:
        return

    def parse(self, path: Path, options: ParseOptions) -> EngineOutput:
        data = path.read_bytes()
        match = re.search(rb"%SCRIPT:(\w+)(?::(\d+))?", data)
        action = match.group(1).decode() if match else "ok"
        arg = int(match.group(2)) if match and match.group(2) else 0
        if action == "crash":
            os._exit(3)
        if action == "hang":  # leave scratch behind, as Tesseract does when it is killed mid-page
            with tempfile.NamedTemporaryFile(prefix="scratch-", delete=False) as scratch:
                scratch.write(data)
        if action in {"hang", "sleep"}:
            time.sleep(arg or 3600)
        if action == "memory":
            raise MemoryError
        if action == "unparseable":
            raise UnparseableError("the engine rejected the document")
        if action == "boom":
            raise ValueError("a message that could quote the document")
        pages = arg or 2
        if options.first_page > pages:
            raise PageRangeError(f"the document has {pages} pages")
        last = min(pages, options.last_page)
        output: EngineOutput = {
            "status": "partial" if action == "partial" else "success",
            "paginated": True,
            "page_count": pages,
            "truncated": pages > last,
            "pages": [
                {
                    "page_no": n,
                    "text": f"página {n}",
                    "markdown": f"## página {n}",
                    "ocr": n % 2 == 0,
                    "ocr_confidence": 0.9 if n % 2 == 0 else None,
                }
                for n in range(options.first_page, last + 1)
            ],
            "errors": ["ocr"] if action == "partial" else [],
        }
        if options.include_document:
            output["document"] = {"schema_name": "scripted"}
        return output


def build(settings: Settings) -> ScriptedEngine:
    return ScriptedEngine(settings)


class FailingEngine(ScriptedEngine):
    def warm(self) -> None:
        raise RuntimeError("model files missing")


def build_failing(settings: Settings) -> FailingEngine:
    return FailingEngine(settings)
