"""Distinguish a password flag mentioned in help text from one with a value."""

import re

from atrium.session.judged_value_max_length import JUDGED_VALUE_MAX_LENGTH


def is_password_flag_mention(match: re.Match[str]) -> bool:
    """Keep the next flag and common help phrases. Quoting or '=' makes a value explicit."""
    if not match[0][-1].isspace():
        return False
    before = match.string[max(0, match.start() - JUDGED_VALUE_MAX_LENGTH) : match.start()]
    after = match.string[match.end() : match.end() + JUDGED_VALUE_MAX_LENGTH]
    return after.startswith("--") or bool(
        re.match(r"is (?:required|optional|deprecated|missing|invalid)\b", after)
        or (
            re.search(r"(?i)\bthe[ \t]+$", before)
            and re.match(r"(?:flag|option|argument|parameter)\b", after)
        )
        or (
            re.search(r"(?i)\b(?:use|provide|pass|supply|set)[ \t]+$", before)
            and re.match(r"(?:to|in|for|when|instead|with)\s", after)
        )
    )
