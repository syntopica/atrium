"""Index the quotes of a line by how each is escaped, in one pass."""

import re


def quote_positions(line: str) -> dict[str, list[int]]:
    r"""Return, for each quote token such as ``"`` or ``\"``, where its quote character sits."""
    positions: dict[str, list[int]] = {}
    # The lookbehind starts a run of backslashes once, which keeps a long one linear.
    for match in re.finditer(r"(?<!\\)\\*+[\"'`]", line):
        positions.setdefault(match[0], []).append(match.end() - 1)
    return positions
