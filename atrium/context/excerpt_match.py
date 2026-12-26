"""Choose the strongest whole-word anchor in a redacted record."""

import re
from collections import Counter

from atrium.context.folded_text_offsets import folded_text_offsets
from atrium.retrieve.fold import fold


def excerpt_match(text: str, query: str) -> tuple[int, int] | None:
    """Prefer a literal phrase, then rare words, breaking ties by length and query order."""
    normalized, offsets = folded_text_offsets(text)
    phrase = fold(query.strip())
    if not phrase:
        return None
    if len(phrase) <= len(normalized):
        exact = re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", normalized, re.IGNORECASE)
        if exact:
            return offsets[exact.start()], offsets[exact.end() - 1] + 1
    terms = dict.fromkeys(re.findall(r"\w+", phrase.casefold()))
    counts: Counter[str] = Counter()
    first: dict[str, tuple[int, int]] = {}
    for match in re.finditer(r"\w+", normalized):
        word = match.group().casefold()
        if word in terms:
            counts[word] += 1
            first.setdefault(word, match.span())
    if not first:
        return None
    best = min(
        (word for word in terms if word in first), key=lambda word: (counts[word], -len(word))
    )
    start, end = first[best]
    return offsets[start], offsets[end - 1] + 1
