"""Redact the password of ``sshpass -p``, as a shell line or as an argument list."""

import re

from atrium.session.redacted_value_end import redacted_value_end
from atrium.session.unquoted_value_character import UNQUOTED_VALUE_CHARACTER


def redact_sshpass_passwords(text: str) -> str:
    """Read only ``sshpass``'s own options, so the ``-p`` of the command it runs stays."""
    gap = r"(?:\\{0,8}[\"'])?(?:[ \t]{0,8},[ \t]{0,8}|(?:[ \t]|\\\r?\n){1,32})"
    argument = r"(?:(?:\\*[\"'])?[^\s\"'\\,]+|\"[^\"\n]*\"|'[^'\n]*')"
    option = rf"(?:\\{{0,8}}[\"'])?-(?:[Vehv]+|[fdP](?:{gap})?{argument})"
    password = re.compile(
        rf"(?:(?<![\w-])|(?<=\\[nrt]))sshpass(?:{gap}{option}){{0,8}}{gap}"
        rf"(?P<outer>\\{{0,8}}[\"'])?-[Vehv]*p(?P<gap>{gap})?(?P<quote>\\*[\"'`])?"
    )
    unquoted = re.compile(f"(?:{UNQUOTED_VALUE_CHARACTER}|`)*")
    pieces: list[str] = []
    done = 0
    for match in password.finditer(text):
        start = match.end()
        if start < done:
            continue
        # Glued inside a quoted argument, the value ends where that quote closes.
        quote = match["quote"] or (None if match["gap"] else match["outer"])
        end = redacted_value_end(text, start, quote, unquoted, lambda value, *_: value != "")
        if end is None:
            continue
        pieces += [text[done:start], "[REDACTED:secret]"]
        done = end
    return "".join(pieces) + text[done:]
