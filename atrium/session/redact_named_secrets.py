"""Redact the value after a key name or label that names a credential."""

import re
from bisect import bisect_left
from functools import partial

from atrium.session.atrium_key_marker import atrium_key_marker
from atrium.session.atrium_key_pattern import ATRIUM_KEY_PATTERN
from atrium.session.is_credential_value import is_credential_value
from atrium.session.is_named_secret_label import is_named_secret_label
from atrium.session.is_password_label import is_password_label
from atrium.session.is_password_literal import is_password_literal
from atrium.session.is_password_variable_name import is_password_variable_name
from atrium.session.judged_value_max_length import JUDGED_VALUE_MAX_LENGTH
from atrium.session.quote_positions import quote_positions
from atrium.session.redacted_value_end import redacted_value_end
from atrium.session.spanish_label_start import spanish_label_start
from atrium.session.unquoted_value_character import UNQUOTED_VALUE_CHARACTER


def redact_named_secrets(text: str) -> str:
    """Cover quoted keys, lowercase and camelCase names, and plain or bold labels.

    A quoted value goes whole. Uppercase ``NAME=value`` is the environment rule's, unless
    ``NAME`` is a password word, the quoted value holds spaces or opens like a path or an
    expansion, which that rule leaves, or a bracket around it closes it. After a prefix, as in ``export NAME=value``, it is
    judged here, and read to the same end as that rule reads it.
    Only lines holding a separator and a credential word are read, which keeps the cost low.
    """
    credential = re.compile(r"(?i)pass|secret|token|key|contrase|clave|_pwd")
    assignment = re.compile(
        r"(?<![\w-])(?P<label>[^\W\d][\w-]*(?: [^\W\d][\w-]*){0,4})"
        r"(?:\*\*|\\*[\"'`])?[ \t]*(?P<separator>:=|=>|==|=|:(?!:))(?:\*\*(?!\*))?[ \t]*"
        r"(?P<quote>\\*[\"'`])?"
    )
    unquoted = re.compile(r"(?:[^\s\"'`,}\\]|(?<=\\)[ \t]|\\(?![nrt\"'\\]))*")
    variable = re.compile(f"{UNQUOTED_VALUE_CHARACTER}*")
    line_end = re.compile(r"[ \t]*(?:\r?\Z|\\[rn])")

    def is_secret(match: re.Match[str], value: str, quoted: bool, end: int) -> bool:
        text, label = match.string, spanish_label_start(match["label"])
        # A bare atrium key keeps its own marker, whatever encoding precedes it.
        if not quoted and ATRIUM_KEY_PATTERN.sub(atrium_key_marker, value) != value:
            return False
        if match["separator"] == "=" and is_password_variable_name(label.split()[-1]):
            return is_password_literal(text, value, quoted=quoted, end=end)
        left = quoted and (" " in value or value.startswith(tuple("$/~.<{(")))
        closed = text[end : end + 1] in (")", "]")
        password = is_password_label(label)
        own = left or closed or password
        if match["separator"] == "=" and label.isupper() and not own:
            return False
        long = len(value) >= JUDGED_VALUE_MAX_LENGTH
        return is_credential_value(
            # The environment reading keeps a comma that only ends a code line.
            value if quoted else value.rstrip(","),
            password=password,
            quoted=quoted,
            delimited=quoted or long or line_end.match(text, end) is not None,
        )

    def redact_line(text: str) -> str:
        pieces: list[str] = []
        done = position = 0
        quotes: dict[str, list[int]] | None = None
        # Not `finditer`: a label rejected for reaching back into a redacted value hides the
        # one after it, which starts where that value ends.
        while (match := assignment.search(text, position)) is not None:
            label, quote = spanish_label_start(match["label"]), match["quote"]
            start = position = match.end()
            if start < done or not is_named_secret_label(label):
                if match.start() < done < match.end():
                    position = done
                continue
            # Such a quote closes a string the label was inside, as in `"Key:") or`.
            if quote and text.startswith((" ", ")", ",", "+", ";", "]", "}"), start):
                quotes = quote_positions(text) if quotes is None else quotes
                if bisect_left(quotes.get(quote, []), start - 1) % 2:
                    quote = None
            # `export NAME=v,w` is read as the environment rule reads `NAME=v,w`.
            name_is_variable = match["separator"] == "=" and label.split()[-1].isupper()
            judge = partial(is_secret, match)
            end = None
            if name_is_variable:
                end = redacted_value_end(text, start, quote, variable, judge)
            if end is None:
                end = redacted_value_end(text, start, quote, unquoted, judge)
            if end is None:
                continue
            pieces += [text[done:start], "[REDACTED:secret]"]
            done = end
        return "".join(pieces) + text[done:]

    return "\n".join(
        redact_line(line) if (":" in line or "=" in line) and credential.search(line) else line
        for line in text.split("\n")
    )
