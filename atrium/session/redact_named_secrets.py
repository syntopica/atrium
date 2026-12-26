"""Redact the value after a key name or label that names a credential."""

import re

from atrium.session.atrium_key_pattern import ATRIUM_KEY_PATTERN
from atrium.session.is_credential_value import is_credential_value
from atrium.session.is_named_secret_label import is_named_secret_label
from atrium.session.is_password_label import is_password_label
from atrium.session.quoted_value_end import quoted_value_end
from atrium.session.reference_value_pattern import REFERENCE_VALUE_PATTERN


def redact_named_secrets(text: str) -> str:
    """Cover quoted keys, lowercase and camelCase names, and plain or bold labels.

    A quoted value goes whole. Uppercase ``NAME=value`` is the environment rule's,
    unless the value is quoted words, of which the other rules would take one.
    Only lines holding a separator and a credential word are read, which keeps the cost low.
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
                token = unquoted.match(text, start)
                end = token.end() if token else start
            value = text[start:end]
            # A bare atrium key keeps its own marker, whatever encoding precedes it.
            if not quoted and ATRIUM_KEY_PATTERN.search(value):
                continue
            if match["separator"] == "=" and label.isupper() and not (quoted and " " in value):
                continue
            if REFERENCE_VALUE_PATTERN.match(value) or not is_credential_value(
                value,
                password=is_password_label(label),
                delimited=quoted or line_end.match(text, end) is not None,
            ):
                continue
            pieces += [text[done:start], "[REDACTED:secret]"]
            done = end
        return "".join(pieces) + text[done:]

    return "\n".join(
        redact_line(line) if (":" in line or "=" in line) and credential.search(line) else line
        for line in text.split("\n")
    )
