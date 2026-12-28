"""Redact the value of an environment assignment that holds a credential."""

import re

from atrium.session.is_non_secret_value import is_non_secret_value
from atrium.session.is_password_label import is_password_label
from atrium.session.is_password_literal import is_password_literal
from atrium.session.is_password_variable_name import is_password_variable_name
from atrium.session.is_secret_variable_name import is_secret_variable_name
from atrium.session.judged_value_max_length import JUDGED_VALUE_MAX_LENGTH
from atrium.session.redact_matched_values import redact_matched_values
from atrium.session.redacted_value_end import redacted_value_end
from atrium.session.unquoted_value_character import UNQUOTED_VALUE_CHARACTER
from atrium.session.value_readings import value_readings

# A value cannot start like a path, a shell expansion or a placeholder:
# the archive held `SECRETS=/Users/...` and `KEY=$(date ...` on 2026-11-06.
_ASSIGNMENT = re.compile(
    r"\b(?P<name>[A-Z][A-Z0-9_]*) ?= ?(?P<quote>\\*[\"'`])?"
    r"(?P<value>(?!\[REDACTED:)(?![$/~.<{(])"
    f"{UNQUOTED_VALUE_CHARACTER}{{8,{JUDGED_VALUE_MAX_LENGTH}}}|)"
)


def redact_environment_secret_assignments(text: str) -> str:
    """Replace a token-shaped value whose variable name says it is a credential.

    `export RESEND_API_KEY=...` is a key; `STOP_KEY = "Escape"` is a key binding
    and stays, a URL is where a credential goes, not one, and code, a variable
    name or a tax reference (`is_non_secret_value`) is not one either. Password
    assignments need no token shape, including ones outside the named-label grammar.

    Limit: a value is judged on its first 256 characters; a redacted one goes whole.
    """
    unquoted = re.compile(f"{UNQUOTED_VALUE_CHARACTER}*")

    def hidden_start(match: re.Match[str]) -> int | tuple[int, int] | None:
        value = match.group("value")
        if not is_secret_variable_name(match["name"]):
            return None
        if is_password_variable_name(match["name"]):
            start = match.start("value")
            end = redacted_value_end(
                text,
                start,
                match["quote"],
                unquoted,
                lambda token, quoted, right: is_password_literal(
                    text, token, quoted=quoted, end=right
                ),
            )
            return (start, end) if end is not None else None
        if not any(
            len(reading) >= 8  # noqa: PLR2004 -- token minimum
            and re.search(r"\d", reading)
            and re.search(r"[A-Za-z]", reading)
            and "://" not in reading
            and not is_non_secret_value(
                reading,
                quoted=bool(match["quote"]),
                password=is_password_label(match["name"]),
            )
            for reading in value_readings(value)
        ):
            return None
        return match.start("value")

    return redact_matched_values(text, _ASSIGNMENT, hidden_start, f"{UNQUOTED_VALUE_CHARACTER}*")
