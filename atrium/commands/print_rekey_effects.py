"""Print what either re-key pass does beyond moving records."""

from typing import Any


def print_rekey_effects(report: dict[str, Any]) -> int:
    """Return exit code 1 when a record was left alone over a collision."""
    if report["carried"] or report["repointed"]:
        print(
            f"  {report['carried']} ledger decisions and {report['repointed']} "
            "supersessions follow the new identities"
        )
    if report["backup"]:
        print(f"  records copied to {report['backup']} before rewriting")
    if report["collided"]:
        print(f"  {report['collided']} collided and were left alone: {report['collisions']}")
        return 1
    return 0
