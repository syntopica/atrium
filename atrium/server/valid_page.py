"""Whether a received page is safe to store."""

from atrium.server.valid_page_path import valid_page_path
from atrium.server.valid_provider_name import valid_provider_name
from atrium.sync.exported_page import ExportedPage


def valid_page(page: ExportedPage) -> bool:
    """Check every field that reaches a path or the index."""
    if not valid_provider_name(page.provider):
        return False
    if page.role not in ("note", "source") or not valid_page_path(page.path):
        return False
    try:
        page.text.encode()
    except (AttributeError, UnicodeEncodeError):  # not text, or a lone surrogate
        return False
    return True
