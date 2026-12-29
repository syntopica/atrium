"""Pick the part of a long passage that shares most words with the question."""

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tokenizers import Tokenizer


def focused_window(tokenizer: "Tokenizer", query: str, text: str, room: int) -> str:
    """Return ``text`` if it fits in ``room`` tokens, else its best window of that size.

    Windows overlap by half and the last one reaches the end. Words of four or
    more letters count once. A tie keeps the earliest window, so a question
    that shares no word with the text gets the head, as today.
    """
    if room < 1:
        raise ValueError("room must be positive")
    offsets = tokenizer.encode(text, add_special_tokens=False).offsets
    if len(offsets) <= room:
        return text
    last = len(offsets) - room
    starts = [*range(0, last, max(1, room // 2)), last]
    windows = [text[offsets[start][0] : offsets[start + room - 1][1]] for start in starts]
    wanted = set(re.findall(r"\w{4,}", query.lower()))
    return max(windows, key=lambda window: len(wanted & set(re.findall(r"\w{4,}", window.lower()))))
