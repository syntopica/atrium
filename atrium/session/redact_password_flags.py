"""Redact the value of a ``--password`` flag."""

import re

from atrium.session.is_credential_value import is_credential_value
from atrium.session.quoted_value_end import quoted_value_end
from atrium.session.reference_value_pattern import REFERENCE_VALUE_PATTERN


def redact_password_flags(text: str) -> str:
    """Judge the value as a password, so a sentence naming the flag stays."""
    flag = re.compile(r"(?<![\w-])--password(?:[ \t]+|=)(?P<quote>\\*[\"'])?")
    unquoted = re.compile(r"[^\s\"'`\\]*")
    line_end = re.compile(r"[ \t]*(?:\r?\n|\\[rn]|\Z)")
    pieces: list[str] = []
    done = 0
    for match in flag.finditer(text):
        start = match.end()
        if start < done:
            continue
        end = None
        if match["quote"]:
            end = quoted_value_end(text, start, match["quote"])
        quoted = end is not None
        if end is None:
            token = unquoted.match(text, start)
            end = token.end() if token else start
        value = text[start:end]
        if REFERENCE_VALUE_PATTERN.match(value) or not is_credential_value(
            value, password=True, delimited=quoted or line_end.match(text, end) is not None
        ):
            continue
        pieces += [text[done:start], "[REDACTED:secret]"]
        done = end
    return "".join(pieces) + text[done:]
