"""What this computer remembers between passes."""

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from atrium.status.publish_json_atomically import publish_json_atomically


@dataclass
class SyncState:
    """Per record its stamp, digest and whether it is settled; per page its digest.

    ``hosted_after`` is the last hosted memory of the server that was received.

    ``records[job_key]`` is ``[stamp, digest, done]``. ``digest`` is ``""`` for an
    episode redaction holds back. ``done`` is true once the server answered for
    that digest, and ``"writer"`` for a hosted memory only the source may send.
    """

    path: Path
    server_id: str = ""
    compared_at: float = 0.0
    records: dict[str, list[Any]] = field(default_factory=dict)
    pages: dict[str, str] = field(default_factory=dict)
    hosted_after: int = 0
    saved_at: float = field(default_factory=time.monotonic)

    @classmethod
    def load(cls, path: Path) -> "SyncState":
        """Read ``path``; a missing or damaged file costs a full pass, nothing else."""
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
            return cls(
                path,
                str(document["server_id"]),
                float(document["compared_at"]),
                dict(document["records"]),
                dict(document["pages"]),
                # A state from before hosted memories has none, and is no reason for a full pass.
                int(document.get("hosted_after", 0)),
            )
        except (OSError, ValueError, KeyError, TypeError):
            return cls(path)

    def save(self) -> None:
        """Replace the file."""
        document = {
            "server_id": self.server_id,
            "compared_at": self.compared_at,
            "records": self.records,
            "pages": self.pages,
            "hosted_after": self.hosted_after,
        }
        publish_json_atomically(self.path, document)
        self.saved_at = time.monotonic()

    def save_if_due(self) -> None:
        """Save when the last save is five seconds old: the file is some 20 MB."""
        if time.monotonic() - self.saved_at >= 5:  # noqa: PLR2004 -- the interval above
            self.save()
