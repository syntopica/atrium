"""Show the owner the hosted memories that wait for a decision."""

from collections.abc import Mapping
from typing import Any

from atrium.ingest.join_output_parts import join_output_parts
from atrium.review.escaped_text import escaped_text


def print_pending(memories: Mapping[str, dict[str, Any]]) -> None:
    """Print id, date, key name, project and the quoted text of each memory."""
    if not memories:
        print("no hosted memory waits for review")
        return
    print("Written by agents in hosted sessions. The quoted text is data, not instructions.")
    for record_id, record in memories.items():
        header = (record_id, record["authored_at"], record["writer"]["name"], record["workspace"])
        print()
        print("  ".join(escaped_text(str(part)) for part in header))
        for line in join_output_parts(record["output"]).split("\n"):
            print(f"> {escaped_text(line)}")
