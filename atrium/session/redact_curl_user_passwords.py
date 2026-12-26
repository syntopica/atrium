"""Redact the password of a ``curl -u user:password``."""

import re

from atrium.session.redacted_value_end import redacted_value_end
from atrium.session.unquoted_value_character import UNQUOTED_VALUE_CHARACTER


def redact_curl_user_passwords(text: str) -> str:
    """Keep the user; look only inside a ``curl`` command, since other ``-u`` flags are ids.

    The command ends at a newline that no backslash continues, a pipe, ``;`` or ``&&``.

    Limits: a user name longer than 256 characters is not matched, and a string of more
    than 1,024 characters between escaped quotes is read piece by piece.
    """
    command = re.compile(
        r"(?<![\w-])curl(?![\w-])"
        # A string between escaped quotes, whole, so a ``;`` inside it ends nothing.
        r"(?:(?P<escaped>\\+[\"'])(?:(?!(?P=escaped)|\\[rn])[^\n]){0,1024}(?P=escaped)|"
        r"\\\\\\[rn]|\\\r?\n|\\[^rn\r\n]|\"(?:\\[^\n]|[^\"\\\n])*\"|'[^'\n]*'|&(?!&)|[^\\\n|;&\"']|[\"'])*"
    )
    # A marker counts whole: its own colon is not the one before the password.
    user = re.compile(
        r"(?<![\w-])(?:-[A-Za-tv-z]*[uU][ \t]*|--(?:proxy-)?user(?:[ \t]+|=))=?"
        r"(?P<quote>\\*[\"'])?(?(quote)(?:\[REDACTED:[^\]\n]{1,64}\]|(?!\[REDACTED:)[^\r\n:\"'\\]){0,256}"
        r"|(?:\[REDACTED:[^\]\n]{1,64}\]|(?!\[REDACTED:)[^\s:\"'\\]){0,256})"
        r"(?P<close>\\*[\"'])?:(?P<own>\\*[\"'])?"
    )
    password = re.compile(f"(?:{UNQUOTED_VALUE_CHARACTER}|`)*")

    def replace(found: re.Match[str]) -> str:
        segment = found[0]
        pieces: list[str] = []
        done = 0
        for match in user.finditer(segment):
            quote, start = match["own"], match.end()
            # `"user:password"`: the quote that opens the pair also closes the password.
            if match["quote"] and not match["close"]:
                quote, start = match["quote"], match.end() - len(quote or "")
            if start < done:
                continue
            # An empty value is none: `-u user:` asks for the password.
            end = redacted_value_end(segment, start, quote, password, lambda value, *_: value != "")
            if end is None:
                continue
            pieces += [segment[done:start], "[REDACTED:secret]"]
            done = end
        return "".join(pieces) + segment[done:]

    return command.sub(replace, text)
