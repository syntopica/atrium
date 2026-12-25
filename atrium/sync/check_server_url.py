"""Whether an address is safe to send the key to."""

from urllib.parse import urlsplit

from atrium.sync.sync_error import SyncError


def check_server_url(url: str) -> str:
    """Return ``url`` with its scheme in lower case and without a final slash.

    Raises:
        SyncError: not HTTPS (plain HTTP is for this machine only), or with a
            user, password, query or fragment. The message never quotes it.
    """
    try:
        parts = urlsplit(url)
        _ = parts.port  # raises on a port that is not a number
        plain = parts.scheme == "http" and parts.hostname in ("localhost", "127.0.0.1", "::1")
        good = (
            (plain or parts.scheme == "https")
            and bool(parts.hostname)
            and "@" not in parts.netloc
            # urllib decodes "%" in a host, so the host checked would not be the host called.
            and "%" not in parts.netloc
            and url.isascii()
            and url.isprintable()
            and not any(character in url for character in " \\?#")
        )
    except ValueError:
        good = False
    if not good:
        raise SyncError(
            "the server address must be https://, or http:// for localhost, 127.0.0.1 or ::1, "
            "with no user, password, query or fragment"
        )
    return (parts.scheme + url[len(parts.scheme) :]).rstrip("/")
