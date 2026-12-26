"""Redact the password of a ``curl -u user:password``."""

import re

from atrium.session.quoted_value_end import quoted_value_end
from atrium.session.reference_value_pattern import REFERENCE_VALUE_PATTERN


def redact_curl_user_passwords(text: str) -> str:
    """Keep the user; look only inside a ``curl`` command, since other ``-u`` flags are ids.

    The command ends at a newline that no backslash continues, a pipe, ``;`` or ``&&``.
    """
    command = re.compile(
        r"(?<![\w-])curl(?![\w-])"
        r"(?:\\\\\\[rn]|\\\r?\n|\\[^rn\r\n]|\"[^\"\n]*\"|'[^'\n]*'|&(?!&)|[^\\\n|;&\"']|[\"'])*"
    )
    user = re.compile(
        r"(?<![\w-])(?:-[A-Za-tv-z]*u[ \t]*|--user(?:[ \t]+|=))=?(?P<quote>\\*[\"'])?"
        r"[^\s:\"'\\]+:"
    )
    password = re.compile(r"[^\s\"'\\]*")

    def replace(found: re.Match[str]) -> str:
        segment = found[0]
        pieces: list[str] = []
        done = 0
        for match in user.finditer(segment):
            start = match.end()
            if start < done:
                continue
            end = None
            if match["quote"]:
                end = quoted_value_end(segment, start, match["quote"])
            if end is None:
                word = password.match(segment, start)
                end = word.end() if word else start
            if end == start or REFERENCE_VALUE_PATTERN.match(segment[start:end]):
                continue
            pieces += [segment[done:start], "[REDACTED:secret]"]
            done = end
        return "".join(pieces) + segment[done:]

    return command.sub(replace, text)
