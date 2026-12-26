"""Leave outside a value the bracket that closes the text around it."""


def unenclosed_value_end(text: str, start: int, end: int) -> int:
    """Return ``end`` moved before the unmatched ``)`` or ``]`` that trail ``text[start:end]``.

    ``(token: V).`` holds ``V``: judged with the ``)``, it reads as code and stays.
    """
    value = text[start:end]
    unmatched = {
        ")": value.count(")") - value.count("\\)") - value.count("("),
        "]": value.count("]") - value.count("\\]") - value.count("["),
    }
    cut = len(value)
    while True:
        at = cut
        while at and value[at - 1] in ".,;:":
            at -= 1
        escaped = at > 1 and value[at - 2] == "\\"
        if not at or escaped or unmatched.get(value[at - 1], 0) <= 0:
            return start + cut
        unmatched[value[at - 1]] -= 1
        cut = at - 1
