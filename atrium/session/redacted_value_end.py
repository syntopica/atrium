"""Read the value after a credential name, and say where it ends when it is to be redacted."""

import re
from collections.abc import Callable

from atrium.session.judged_value_max_length import JUDGED_VALUE_MAX_LENGTH
from atrium.session.quoted_reference_pattern import QUOTED_REFERENCE_PATTERN
from atrium.session.quoted_value_end import quoted_value_end
from atrium.session.reference_value_pattern import REFERENCE_VALUE_PATTERN
from atrium.session.unenclosed_value_end import unenclosed_value_end
from atrium.session.unswallowed_value_end import unswallowed_value_end
from atrium.session.value_readings import value_readings


def redacted_value_end(
    text: str,
    start: int,
    quote: str | None,
    unquoted: re.Pattern[str],
    is_secret: Callable[[str, bool, int], bool],
) -> int | None:
    """Return the end of the value at ``start``, or ``None`` when it stays.

    A value opened by ``quote`` and closed goes whole, else ``unquoted`` reads it. A
    reference stays; ``is_secret(value, quoted, end)`` judges the rest.

    Limit: an unquoted value is judged on its first 256 characters; a redacted one goes whole.
    """
    end = quoted_value_end(text, start, quote) if quote else None
    quoted = end is not None
    long = False
    if end is None:
        token = unquoted.match(text, start, start + JUDGED_VALUE_MAX_LENGTH)
        end = token.end() if token else start
        long = end - start >= JUDGED_VALUE_MAX_LENGTH
        if not long:
            end = unenclosed_value_end(text, start, end)
    value = text[start:end]
    if quoted:
        if QUOTED_REFERENCE_PATTERN.fullmatch(value) or not is_secret(value, quoted, end):
            return None
    elif not any(
        not REFERENCE_VALUE_PATTERN.match(reading)
        and is_secret(reading, quoted, start + len(reading))
        for reading in value_readings(value)
    ):
        return None
    if long and (rest := unquoted.match(text, end)):
        end = unenclosed_value_end(text, start, rest.end())
    return end if quoted else unswallowed_value_end(text, start, end)
