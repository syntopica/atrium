"""Redact ``key = value`` secrets by key name, as the exporter does."""

import re

from atrium.session.assigned_secret_keys import ASSIGNED_SECRET_KEYS
from atrium.session.is_non_secret_value import is_non_secret_value
from atrium.session.is_password_label import is_password_label
from atrium.session.judged_value_max_length import JUDGED_VALUE_MAX_LENGTH
from atrium.session.redact_matched_values import redact_matched_values
from atrium.session.reference_value_pattern import REFERENCE_VALUE_PATTERN

_PATTERNS = [
    re.compile(
        rf"(\b(?P<key>{re.escape(key)})\b\s*[=:]\s*)[\"']?(?P<value>(?!\[REDACTED:)"
        rf"[^\s,\"'}}\0]{{8,{JUDGED_VALUE_MAX_LENGTH}}})",
        re.IGNORECASE,
    )
    for key in ASSIGNED_SECRET_KEYS
]


def redact_assigned_secrets(text: str) -> str:
    """Replace the value of every assigned secret with ``[REDACTED:secret]``.

    Same keys and same shape as scribe's `redactAssignedSecrets.ts`: a value of
    eight or more non-delimiter characters after ``key =`` or ``key:``,
    optionally quoted, unless `is_non_secret_value` says it is not a credential.
    Unlike scribe, a reference (``op://``, ``$VAR``, a placeholder) stays, and a code
    shape in quotes does not spare a value.
    """

    def hidden_start(match: re.Match[str]) -> int | None:
        # Leave --password= to the flag reader. Splitting at whitespace here
        # would discard the opening quote and expose the rest of the value.
        if match[1].casefold() == "password=" and re.search(
            r"(?<![\w-])--$", match.string[max(0, match.start() - 3) : match.start()]
        ):
            return None
        reference = REFERENCE_VALUE_PATTERN.match(match.string, match.start("value"))
        value = match["value"]
        quoted = match.string[match.start("value") - 1] in "\"'" or value.startswith("`")
        if reference or is_non_secret_value(
            value.strip("`"), quoted=quoted, password=is_password_label(match["key"])
        ):
            return None
        return match.end(1)

    for pattern in _PATTERNS:
        text = redact_matched_values(text, pattern, hidden_start, r"[^\s,\"'}\0]*")
    return text
