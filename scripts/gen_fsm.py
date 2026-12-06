"""Generate apps/platform/api/platform_api/services/seia_fsm_gen.py from the Lean transition table (ADR-0018).

Runs the Lean generator (`lake exe seia-gen` in formal/lean), prefixes a header naming the
sha256 of the Lean sources, and formats the result with ruff so the committed file is stable.
`make gen-fsm` runs this; CI regenerates and fails on any diff.
"""

import hashlib
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEAN = ROOT / "formal" / "lean"
OUT = ROOT / "apps" / "platform" / "api" / "platform_api" / "services" / "seia_fsm_gen.py"


def lean_sources_hash() -> str:
    digest = hashlib.sha256()
    for path in sorted(LEAN.glob("**/*.lean")):
        if ".lake" in path.parts:
            continue
        digest.update(path.relative_to(LEAN).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def main() -> int:
    body = subprocess.run(["lake", "exe", "seia-gen"], cwd=LEAN, check=True, capture_output=True, text=True).stdout
    header = (
        f"# GENERATED from formal/lean (sha256 {lean_sources_hash()}) by scripts/gen_fsm.py.\n"
        "# Do not edit: change the Lean table and run `make gen-fsm` (ADR-0018).\n"
    )
    OUT.write_text(header + body, encoding="utf-8")
    subprocess.run(["uv", "run", "ruff", "format", "--quiet", str(OUT)], cwd=ROOT, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
