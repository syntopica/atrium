"""Read private patterns only from the operator's configuration."""

import os
import re
from pathlib import Path


def private_patterns() -> list[re.Pattern[str]]:
    """Refuse an absent, unusable or invalid list without exposing its contents."""
    path = os.environ.get("SYNTOPICA_PERSONAL_DATA_PATTERNS")
    if not path and (data := os.environ.get("SYNTOPICA_DATA")):
        path = str(Path(data) / ".config" / "personal-data-patterns.txt")
    if not path:
        raise ValueError("Set SYNTOPICA_PERSONAL_DATA_PATTERNS to a private pattern file.")
    try:
        expressions = [
            re.compile(line, re.IGNORECASE | re.MULTILINE)
            for line in Path(path).read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")
        ]
    except (OSError, UnicodeError, re.error, OverflowError):
        raise ValueError("Private pattern file is unreadable or invalid.") from None
    if not expressions:
        raise ValueError("Private pattern file has no patterns.")
    return expressions
