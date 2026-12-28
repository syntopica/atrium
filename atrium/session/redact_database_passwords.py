"""Redact the password glued to a MySQL or MariaDB client's ``-p``."""

import re

from atrium.session.is_published_port import is_published_port
from atrium.session.may_name_container import may_name_container
from atrium.session.redacted_value_end import redacted_value_end
from atrium.session.shell_command_rest_pattern import SHELL_COMMAND_REST_PATTERN
from atrium.session.unquoted_value_character import UNQUOTED_VALUE_CHARACTER


def redact_database_passwords(text: str) -> str:
    """Look only inside a client command, as a shell line or as an argument list.

    Any value goes, however short, except a reference, or a port where the client's name
    may be a container. Limit: an argument list spread over several lines is not read.
    """
    command = re.compile(
        r"(?:(?<![\w-])|(?<=\\[nrt]))(?:mysql[a-z_]*|mariadb(?:[-_][a-z]+)*|mycli)"
        r"(?=\\*[\"']?[\s,])" + SHELL_COMMAND_REST_PATTERN
    )
    # Only flags that take no argument may be bundled before ``p``.
    option = re.compile(
        r"(?:(?<=\s)|(?P<outer>(?<![\w\\])\\{0,8}[\"']))-[ABCEGHNXbfinqrstvw]*p"
        r"(?:(?P<quote>\\*[\"'`])(?![\s,)}\]])|(?=[^\s\"'`\\]|\\[^nrt\"'\\]))"
    )
    unquoted = re.compile(f"(?:{UNQUOTED_VALUE_CHARACTER}|`)*")

    def replace(found: re.Match[str]) -> str:
        segment = found[0]
        container = may_name_container(found.string[max(0, found.start() - 512) : found.start()])
        pieces: list[str] = []
        done = 0
        for match in option.finditer(segment):
            start = match.end()
            if start < done:
                continue
            end = redacted_value_end(
                segment,
                start,
                match["quote"] or match["outer"],
                unquoted,
                lambda value, *_: value != "" and not (container and is_published_port(value)),
            )
            if end is None:
                continue
            pieces += [segment[done:start], "[REDACTED:secret]"]
            done = end
        return "".join(pieces) + segment[done:]

    return command.sub(replace, text)
