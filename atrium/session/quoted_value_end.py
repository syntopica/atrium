"""Find the quote that closes a value, however many times its quotes are escaped."""


def quoted_value_end(text: str, start: int, quote: str) -> int | None:
    r"""Return where the value opened by ``quote`` (as ``"`` or ``\"``) ends, or ``None``.

    A quote escaped more deeply than the opening one belongs to the value. The search
    stays on the line and within 4096 characters, so unmatched quotes cost linear time.
    """
    depth = len(quote) - 1
    newline = text.find("\n", start, start + 4096)
    limit = newline if newline >= 0 else start + 4096
    position = text.find(quote[-1], start, limit)
    while position >= 0:
        run = 0
        while position - run > start and text[position - run - 1] == "\\":
            run += 1
        if run % (2 * depth + 2) == depth:
            return position - depth
        position = text.find(quote[-1], position + 1, limit)
    return None
