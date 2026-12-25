"""Whether a received page is safe to store."""

import re

from atrium.server.valid_page_path import valid_page_path
from atrium.sync.exported_page import ExportedPage


def valid_page(page: ExportedPage) -> bool:
    """Check every field that reaches a path or the index."""
    provider = page.provider
    if not isinstance(provider, str) or provider == "synthesis":
        return False
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", provider):
        return False
    if page.role not in ("note", "source") or not valid_page_path(page.path):
        return False
    try:
        page.text.encode()
    except (AttributeError, UnicodeEncodeError):  # not text, or a lone surrogate
        return False
    return True
