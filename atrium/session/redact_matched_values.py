"""Redact the value of every name-and-value match, never reading past one that is spared."""

import re
from collections.abc import Callable

from atrium.session.unswallowed_value_end import unswallowed_value_end


def redact_matched_values(
    text: str,
    pattern: re.Pattern[str],
    hidden_start: Callable[[re.Match[str]], int | tuple[int, int] | None],
    rest: str = "",
) -> str:
    """Replace from ``hidden_start(match)`` to the end of the value; ``None`` spares it.

    An explicit (start, end) span has already been read, including any quoted spaces.
    A spared value may hold the next name, as in ``A=x;PASSWORD=y``, so the search
    resumes where that value starts. ``rest`` reads what a bounded ``value`` group left.
    """
    tail = re.compile(rest)
    pieces: list[str] = []
    done = position = 0
    while (match := pattern.search(text, position)) is not None:
        start = hidden_start(match)
        if start is None:
            position = match.start("value")
            continue
        if isinstance(start, tuple):
            left, right = start
            pieces += [text[done:left], "[REDACTED:secret]"]
            done = position = right
            continue
        found = tail.match(text, match.end("value"))
        pieces += [text[done:start], "[REDACTED:secret]"]
        end = found.end() if found else match.end("value")
        done = position = unswallowed_value_end(text, start, end)
    return "".join(pieces) + text[done:]
