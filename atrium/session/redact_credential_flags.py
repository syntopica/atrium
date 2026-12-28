"""Redact the value of a flag whose name ends in a credential word."""

import re
from functools import partial

from atrium.session.is_credential_value import is_credential_value
from atrium.session.is_named_secret_label import is_named_secret_label
from atrium.session.is_password_flag_mention import is_password_flag_mention
from atrium.session.is_password_label import is_password_label
from atrium.session.is_password_literal import is_password_literal
from atrium.session.judged_value_max_length import JUDGED_VALUE_MAX_LENGTH
from atrium.session.redacted_value_end import redacted_value_end
from atrium.session.unquoted_value_character import UNQUOTED_VALUE_CHARACTER


def redact_credential_flags(text: str) -> str:
    """Judge ``--token V`` like ``token: V``, so ``--key-file`` and a named flag stay."""
    flag = re.compile(r"(?<![\w-])--(?P<name>[^\W\d][\w-]*)(?:[ \t]+|=)(?P<quote>\\*[\"'`])?")
    unquoted = re.compile(f"{UNQUOTED_VALUE_CHARACTER}*")
    line_end = re.compile(r"[ \t]*(?:\r?\n|\\[rn]|\Z)")

    def is_secret(name: str, value: str, quoted: bool, end: int) -> bool:
        if is_password_label(name):
            return is_password_literal(text, value, quoted=quoted, end=end)
        long = len(value) >= JUDGED_VALUE_MAX_LENGTH
        return is_credential_value(
            value,
            password=False,
            quoted=quoted,
            delimited=quoted or long or line_end.match(text, end) is not None,
        )

    pieces: list[str] = []
    done = 0
    for match in flag.finditer(text):
        start = match.end()
        if start < done or not is_named_secret_label(match["name"]):
            continue
        if is_password_label(match["name"]) and is_password_flag_mention(match):
            continue
        judge = partial(is_secret, match["name"])
        end = redacted_value_end(text, start, match["quote"], unquoted, judge)
        if end is None:
            continue
        pieces += [text[done:start], "[REDACTED:secret]"]
        done = end
    return "".join(pieces) + text[done:]
