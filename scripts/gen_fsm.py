"""Generate apps/platform/api/platform_api/services/seia_fsm_gen.py from the Lean transition table (ADR-0018).

Runs the Lean generator (`lake exe seia-gen` in formal/lean), prefixes a header naming the
sha256 of the Lean sources, fills in `KERNEL_SHA256` with the same hash, and formats the result with ruff so the committed file is stable.
`make gen-fsm` runs this; CI regenerates and fails on any diff.
"""

import hashlib
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEAN = ROOT / "formal" / "lean"
OUT = ROOT / "apps" / "platform" / "api" / "platform_api" / "services" / "seia_fsm_gen.py"


LAKE_CONFIG = ("lakefile.toml", "lean-toolchain", "lake-manifest.json")


def lean_sources_hash() -> str:
    """The kernel's version: every Lean source and the Lake config that builds it, line endings normalised."""
    paths = [p for p in LEAN.glob("**/*.lean") if ".lake" not in p.parts]
    paths += [LEAN / name for name in LAKE_CONFIG]
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update(path.relative_to(LEAN).as_posix().encode())
        digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def main() -> int:
    body = subprocess.run(["lake", "exe", "seia-gen"], cwd=LEAN, check=True, capture_output=True, text=True).stdout
    sha = lean_sources_hash()
    if body.count("@KERNEL_SHA256@") != 1:
        raise SystemExit("gen_fsm: the Lean generator must emit the KERNEL_SHA256 placeholder exactly once")
    body = body.replace("@KERNEL_SHA256@", sha)
    header = (
        f"# GENERATED from formal/lean (sha256 {sha}) by scripts/gen_fsm.py.\n"
        "# Do not edit: change the Lean table and run `make gen-fsm` (ADR-0018).\n"
    )
    OUT.write_text(header + body, encoding="utf-8")
    subprocess.run(["uv", "run", "ruff", "format", "--quiet", str(OUT)], cwd=ROOT, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
