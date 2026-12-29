"""Leave outside a redacted value the name of the credential that follows it."""

import re

from atrium.session.is_named_secret_label import is_named_secret_label
from atrium.session.spaced_joined_names import SPACED_JOINED_NAMES


def unswallowed_value_end(text: str, start: int, end: int) -> int:
    """Return ``end`` moved before a joined name whose value is still to be read.

    ``V;api_key: W`` or ``V/--password W``: hidden with ``V``, the name is lost and
    ``W`` stays. A ``/`` joins only a flag, ``curl`` or an ``Authorization`` header, since
    base64 holds it. A name that spaces part from its separator counts only when listed
    and followed by one plain token with a digit.
    """
    name = re.compile(
        r"[;&|,/](?i:authorization):(?=[ \t])"
        r"|[;&|,/](?:--(?P<flag>[A-Za-z][\w-]{0,64})|curl)(?=[ \t])"
        r"|[;&|,](?P<label>[A-Za-z_][\w-]{0,64})(?P<separator>[:=])?(?=[ \t])"
    )
    # Read past ``end`` on its own: the spaces and separator after a bare name lie there.
    # Only one plain token may follow: a reader of a longer value could swallow the next
    # flag or command and leave that one's secret. The digit keeps command names out.
    spaced = re.compile(r"[ \t]+[:=][ \t]*([\"'`]?)(?=[A-Za-z_.+=-]*[0-9])[\w.+=-]{8,}\1(?=\s|$)")
    # The space after the name lies past ``end``.
    for found in name.finditer(text, start, end + 1):
        label = found["label"] or found["flag"]
        if found.end() != end or (
            found["label"]
            and not found["separator"]
            and (
                found["label"].casefold() not in SPACED_JOINED_NAMES or not spaced.match(text, end)
            )
        ):
            continue
        if label is None or is_named_secret_label(label):
            return found.start()
    return end
