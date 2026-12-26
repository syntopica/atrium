"""Read which shared repositories are serving pages from before a refused pull."""

import json
from pathlib import Path

from atrium.status.pull_refusals_file import pull_refusals_file


def read_pull_refusals(stamp: Path) -> dict[str, str]:
    """Return ``{provider: reason}``, empty when every attempted pull succeeded.

    A damaged file reads as one refusal, never as current pages.
    """
    try:
        document = json.loads(pull_refusals_file(stamp).read_text(encoding="utf-8"))
        return {str(provider): str(reason) for provider, reason in document.items()}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, AttributeError):
        return {"unknown": "unreadable record"}
