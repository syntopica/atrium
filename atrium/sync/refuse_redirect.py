"""Keep the key from following a redirect."""

from typing import Any
from urllib.request import HTTPRedirectHandler


class RefuseRedirect(HTTPRedirectHandler):
    """Make every redirect an ``HTTPError``: the next address would receive the key."""

    def redirect_request(self, *_args: Any) -> None:
        """Offer no request to follow."""
