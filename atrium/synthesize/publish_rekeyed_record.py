"""Move one record to its new name without ever replacing another claim."""

import json
import os
from pathlib import Path
from typing import Any

from atrium.forget.fsync_directory import fsync_directory
from atrium.synthesize.write_record_temporary import write_record_temporary


def publish_rekeyed_record(source: Path, destination: Path, record: dict[str, Any]) -> bool:
    """Publish then unlink; ``False`` keeps ``source`` because another claim arrived.

    An interruption between the two leaves both files with one content at the
    destination, which a rerun recognises and finishes.
    """
    temporary = write_record_temporary(destination, record)
    try:
        if source == destination:
            temporary.replace(destination)
        else:
            os.link(temporary, destination)
    except FileExistsError:
        if json.loads(destination.read_text(encoding="utf-8")) != record:
            return False
    finally:
        temporary.unlink(missing_ok=True)
    fsync_directory(destination.parent)
    if source != destination:
        source.unlink(missing_ok=True)
        fsync_directory(source.parent)
    return True
