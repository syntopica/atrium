"""Redact the value of a flag whose name ends in a credential word."""

import re

from atrium.session.is_credential_value import is_credential_value
from atrium.session.is_named_secret_label import is_named_secret_label
from atrium.session.is_password_label import is_password_label
from atrium.session.judged_value_max_length import JUDGED_VALUE_MAX_LENGTH
from atrium.session.quoted_reference_pattern import QUOTED_REFERENCE_PATTERN
from atrium.session.quoted_value_end import quoted_value_end
from atrium.session.reference_value_pattern import REFERENCE_VALUE_PATTERN


def redact_credential_flags(text: str) -> str:
    """Judge ``--token V`` like ``token: V``, so ``--key-file`` and a named flag stay.

    Limit: an unquoted value is judged on its first 256 characters; a redacted one goes whole.
    """
    flag = re.compile(r"(?<![\w-])--(?P<name>[^\W\d][\w-]*)(?:[ \t]+|=)(?P<quote>\\*[\"'])?")
    unquoted = re.compile(r"[^\s\"'`\\]*")
    line_end = re.compile(r"[ \t]*(?:\r?\n|\\[rn]|\Z)")
    pieces: list[str] = []
    done = 0
    for match in flag.finditer(text):
        start = match.end()
        if start < done or not is_named_secret_label(match["name"]):
            continue
        end = None
        if match["quote"]:
            end = quoted_value_end(text, start, match["quote"])
        quoted = end is not None
        if end is None:
            token = unquoted.match(text, start, start + JUDGED_VALUE_MAX_LENGTH)
            end = token.end() if token else start
        value = text[start:end]
        long = not quoted and end - start >= JUDGED_VALUE_MAX_LENGTH
        reference = (
            QUOTED_REFERENCE_PATTERN.fullmatch(value)
            if quoted
            else REFERENCE_VALUE_PATTERN.match(value)
        )
        if reference or not is_credential_value(
            value,
            password=is_password_label(match["name"]),
            quoted=quoted,
            delimited=quoted or long or line_end.match(text, end) is not None,
        ):
            continue
        if long and (rest := unquoted.match(text, end)):
            end = rest.end()
        pieces += [text[done:start], "[REDACTED:secret]"]
        done = end
    return "".join(pieces) + text[done:]
