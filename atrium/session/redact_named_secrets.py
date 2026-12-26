"""Redact the value after a key name or label that names a credential."""

import re

from atrium.session.atrium_key_marker import atrium_key_marker
from atrium.session.atrium_key_pattern import ATRIUM_KEY_PATTERN
from atrium.session.is_credential_value import is_credential_value
from atrium.session.is_named_secret_label import is_named_secret_label
from atrium.session.is_password_label import is_password_label
from atrium.session.judged_value_max_length import JUDGED_VALUE_MAX_LENGTH
from atrium.session.quoted_reference_pattern import QUOTED_REFERENCE_PATTERN
from atrium.session.quoted_value_end import quoted_value_end
from atrium.session.reference_value_pattern import REFERENCE_VALUE_PATTERN


def redact_named_secrets(text: str) -> str:
    """Cover quoted keys, lowercase and camelCase names, and plain or bold labels.

    A quoted value goes whole. Uppercase ``NAME=value`` is the environment rule's, unless
    the quoted value holds spaces or opens like a path or an expansion, which it leaves.
    Only lines holding a separator and a credential word are read, which keeps the cost low.
    Limit: an unquoted value is judged on its first 256 characters; a redacted one goes whole.
    """
    credential = re.compile(r"(?i)pass|secret|token|key|contrase|clave")
    assignment = re.compile(
        r"(?<![\w-])(?P<label>[^\W\d][\w-]*(?: [^\W\d][\w-]*){0,4})"
        r"(?:\*\*|\\*[\"'`])?[ \t]*(?P<separator>:=|=>|==|=|:(?!:))(?:\*\*)?[ \t]*"
        r"(?P<quote>\\*[\"'`])?"
    )
    unquoted = re.compile(r"(?:[^\s\"'`,}\\]|\\(?![nrt\"'\\]))*")
    line_end = re.compile(r"[ \t]*(?:\r?\Z|\\[rn])")

    def redact_line(text: str) -> str:
        pieces: list[str] = []
        done = 0
        for match in assignment.finditer(text):
            label, quote = match["label"], match["quote"]
            start = match.end()
            if start < done or not is_named_secret_label(label):
                continue
            end = None
            # A quote followed by these closes a string the label was inside, as in `"Key:") or`.
            if quote and not text.startswith((" ", ")", ",", "+", ";", "]", "}"), start):
                end = quoted_value_end(text, start, quote)
            quoted = end is not None
            if end is None:
                token = unquoted.match(text, start, start + JUDGED_VALUE_MAX_LENGTH)
                end = token.end() if token else start
            value = text[start:end]
            long = not quoted and end - start >= JUDGED_VALUE_MAX_LENGTH
            # A bare atrium key keeps its own marker, whatever encoding precedes it.
            if not quoted and ATRIUM_KEY_PATTERN.sub(atrium_key_marker, value) != value:
                continue
            left = quoted and (" " in value or value.startswith(tuple("$/~.<{(")))
            if match["separator"] == "=" and label.isupper() and not left:
                continue
            reference = (
                QUOTED_REFERENCE_PATTERN.fullmatch(value)
                if quoted
                else REFERENCE_VALUE_PATTERN.match(value)
            )
            if reference or not is_credential_value(
                value,
                password=is_password_label(label),
                quoted=quoted,
                delimited=quoted or long or line_end.match(text, end) is not None,
            ):
                continue
            if long and (rest := unquoted.match(text, end)):
                end = rest.end()
            pieces += [text[done:start], "[REDACTED:secret]"]
            done = end
        return "".join(pieces) + text[done:]

    return "\n".join(
        redact_line(line) if (":" in line or "=" in line) and credential.search(line) else line
        for line in text.split("\n")
    )
