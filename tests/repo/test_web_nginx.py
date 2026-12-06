"""The web image's nginx serves every built asset with a MIME type the browser accepts (HIF-123).

Vite emits maplibre's worker as a `.mjs` file. Browsers refuse to start a module worker whose
response is not JavaScript, and the stock mime.types has no `.mjs` entry, so the map died with
"Worker failed to load" in the Docker stack while it worked under the Vite dev server.
"""

import re
from pathlib import Path

CONF = Path(__file__).resolve().parents[2] / "apps/platform/web/nginx.conf.template"


def _types_blocks(conf: str) -> list[str]:
    return re.findall(r"\btypes\s*\{([^}]*)\}", conf)


def test_mjs_is_served_as_javascript() -> None:
    conf = CONF.read_text()
    mapped = [b for b in _types_blocks(conf) if re.search(r"\b(text|application)/javascript\s+[^;]*\bmjs\b", b)]
    assert mapped, "nginx must map .mjs to a JavaScript MIME type, or the map's worker never starts"


def test_the_stock_types_stay_loaded() -> None:
    # A `types` block replaces the inherited map, so the stock list must be included next to it:
    # without it CSS, JS and fonts would all be served as application/octet-stream.
    conf = CONF.read_text()
    assert re.search(r"^\s*include\s+/etc/nginx/mime\.types;", conf, re.MULTILINE)


def test_uploads_up_to_the_api_limit_pass_nginx() -> None:
    # J-01: nginx's 1 MB default answered 413 to any larger PDF before the API saw it.
    from platform_api.services.case_documents import MAX_BYTES

    match = re.search(r"^\s*client_max_body_size\s+(\d+)m;", CONF.read_text(), re.MULTILINE)
    assert match, "nginx needs client_max_body_size, or uploads over 1 MB get a 413"
    assert int(match.group(1)) * 1024 * 1024 == MAX_BYTES
