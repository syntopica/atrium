"""Leave outside a value the bracket that closes the text around it."""

import re

from atrium.session.judged_value_max_length import JUDGED_VALUE_MAX_LENGTH


def unenclosed_value_end(text: str, start: int, end: int) -> int:
    r"""Return ``end`` moved before the unmatched ``)`` or ``]`` that trail ``text[start:end]``.

    ``(token: V).`` holds ``V``: judged with the ``)``, it reads as code and stays. A
    backslash after that bracket, as in ``(token V)\;``, is outside with it.
    """
    value = text[start:end]
    # An unmatched bracket before a shell escape or a continuation ends the value.
    # Only in a short value: counting before each bracket of a long one would be quadratic.
    short = value if len(value) < JUDGED_VALUE_MAX_LENGTH else ""
    for closer in re.finditer(r"(?<!\\)[)\]](?=\\(?![A-Za-z0-9]))", short):
        head = value[: closer.end()]
        if head.count(closer[0]) > head.count("(" if closer[0] == ")" else "["):
            value = head
            break
    unmatched = {
        ")": value.count(")") - value.count("\\)") - value.count("("),
        "]": value.count("]") - value.count("\\]") - value.count("["),
    }
    cut = len(value)
    while True:
        at = cut
        while at and value[at - 1] in ".,;:&|":
            at -= 1
        escaped = at > 1 and value[at - 2] == "\\"
        if not at or escaped or unmatched.get(value[at - 1], 0) <= 0:
            return start + cut
        unmatched[value[at - 1]] -= 1
        cut = at - 1
