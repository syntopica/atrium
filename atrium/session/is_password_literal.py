"""Judge a password after the value reader has ruled out references."""

import re

from atrium.session.is_code_reference_value import is_code_reference_value
from atrium.session.is_variable_name_value import is_variable_name_value
from atrium.session.judged_value_max_length import JUDGED_VALUE_MAX_LENGTH
from atrium.session.reference_value_pattern import REFERENCE_VALUE_PATTERN


def is_password_literal(text: str, value: str, *, quoted: bool, end: int) -> bool:
    """Require a literal, regardless of length or character mix, and spare masks."""
    if not value or re.fullmatch(r"\*{3,}|\.{3,}", value):
        return False
    if quoted:
        return True
    # An alternate reading may omit a closing bracket or stop at a space.
    start = end - len(value)
    if value.startswith(("<", "[")) and REFERENCE_VALUE_PATTERN.match(text, start):
        return False
    token = text[start : start + JUDGED_VALUE_MAX_LENGTH]
    if token.startswith(("$(", "[HOME]/")):
        return False
    access = re.match(
        r"""[A-Za-z_$][\w.$]*(?:\([^()\n]*\)|\[(?:\d+|[A-Z_]\w*|["'][^"'\n]+["'])\])""",
        token,
    )
    if access and re.match(
        r"(?:\.[A-Za-z_$][\w$]*\([^()\n]*\))*(?=$|[,;)\]\s])", token[access.end() :]
    ):
        return False
    bare = value.rstrip(",")
    return not (is_code_reference_value(bare) or is_variable_name_value(bare))
