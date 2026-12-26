"""Keep the refused pulls until a later pull of the same repository succeeds."""

from collections.abc import Collection, Mapping
from pathlib import Path

from atrium.status.publish_json_atomically import publish_json_atomically
from atrium.status.pull_refusals_file import pull_refusals_file
from atrium.status.read_pull_refusals import read_pull_refusals


def record_pull_refusals(
    stamp: Path, outcomes: Mapping[str, str | None], configured: Collection[str]
) -> None:
    """Merge this run's ``outcomes``: a reason sets an entry, ``None`` clears it.

    A repository this run never pulled keeps its entry; one no longer in
    ``configured`` loses it.
    """
    merged = {**read_pull_refusals(stamp), **outcomes}
    refused = {name: reason for name, reason in merged.items() if reason and name in configured}
    if refused:
        publish_json_atomically(pull_refusals_file(stamp), refused)
    else:
        pull_refusals_file(stamp).unlink(missing_ok=True)
