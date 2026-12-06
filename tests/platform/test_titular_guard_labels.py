"""Every guard the kernel can report as missing has a Spanish label in the titular's screen.

The API types `missing_guards` as plain strings, so TypeScript cannot check this one; a new guard
in the Lean table fails here until the titular's labels name it.
"""

import re
from pathlib import Path

from platform_api.services import seia_fsm_gen as fsm

LABELS = Path(__file__).parents[2] / "apps/platform/web/src/features/titular/labels.ts"


def test_every_kernel_guard_has_a_titular_label() -> None:
    guards = {g for row in fsm.TABLE for g in row.guards}
    block = re.search(r"const GUARDS = \{(.*?)\n\}", LABELS.read_text(), re.DOTALL)
    assert block, "labels.ts has no GUARDS table"
    labelled = set(re.findall(r"^\s+(\w+):", block.group(1), re.MULTILINE))
    assert sorted(guards - labelled) == []
