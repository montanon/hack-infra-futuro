"""What a claimed run carries, and how a step says it lost its lease or found docparse inconsistent.

Shared by the parse worker and the unpack step (HIF-104, HIF-173): one queue (``parse_run``), two operations.
"""

from dataclasses import dataclass

PARSE = "parse"
UNPACK = "unpack"


@dataclass(frozen=True, slots=True)
class Claimed:
    run_id: int
    attempts: int
    blob_id: int
    blob_key: str
    blob_bytes: int
    blob_sha256: str
    engine_sha256: str
    config_sha256: str
    operation: str = PARSE  # the run engine's "operation": an archive's run unpacks it


@dataclass(frozen=True, slots=True)
class RunOutcome:
    run_id: int
    status: str  # ok, partial, a final error status, "retry", "released" or "fenced"
    pages: int = 0
    chunks: int = 0
    members: int = 0  # an unpack's member files written


class FencedOutError(Exception):
    """Another worker re-claimed the run while this one worked: discard the work, write nothing."""


class InconsistentError(Exception):
    """docparse's answers contradict each other or the run (another engine, windows that do not follow on)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code
