"""Leave outside a redacted value the name of the credential that follows it."""

import re

from atrium.session.is_named_secret_label import is_named_secret_label


def unswallowed_value_end(text: str, start: int, end: int) -> int:
    """Return ``end`` moved before a joined name whose value is still to be read.

    ``V;api_key: W`` or ``V/--password W``: hidden with ``V``, the name is lost and
    ``W`` stays. A ``/`` joins only a flag, ``curl`` or an ``Authorization`` header, since base64
    holds it.
    """
    name = re.compile(
        r"[;&|,/](?i:authorization):(?=[ \t])"
        r"|[;&|,](?P<label>[A-Za-z_][\w-]{0,64})(?:[:=]|(?=[ \t]+[:=]))(?=[ \t])"
        r"|[;&|,/](?:--(?P<flag>[A-Za-z][\w-]{0,64})|curl)(?=[ \t])"
    )
    # The space after the name lies past ``end``.
    for found in name.finditer(text, start, end + 1):
        label = found["label"] or found["flag"]
        if found.end() == end and (label is None or is_named_secret_label(label)):
            return found.start()
    return end
