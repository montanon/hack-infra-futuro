"""The committed expediente artifacts match the code that writes them and the tests' contract.

Like ``check-map-data``, this fails when the artifacts under ``hif_similares/data`` drift from
the contract (hard rule 5). It needs no submodule: it reads the committed artifacts.

Stub until the expediente-pack task implements it.
"""

import sys


def main() -> int:
    """Validate the committed expediente artifacts; 0 when they match the contract."""
    print("expediente-data: checker not implemented yet")
    return 1


if __name__ == "__main__":
    sys.exit(main())
