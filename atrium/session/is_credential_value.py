"""Tell a value worth redacting from prose, a path, code or a reference."""

import re

from atrium.session.is_file_path_value import is_file_path_value
from atrium.session.is_non_secret_value import is_non_secret_value


def is_credential_value(value: str, *, password: bool, quoted: bool, delimited: bool) -> bool:
    """Whether a value of eight characters or more reads as the credential its label promises.

    A password is one when ``delimited`` (quoted, or alone to the end of its line), or
    when it holds a digit, a symbol or mixed case. A key or token needs letters and digits.
    """
    bare = value.rstrip(".,;:")
    if len(bare) < 8 or is_non_secret_value(value, quoted=quoted, password=password):  # noqa: PLR2004 -- as scribe
        return False
    has_digit = re.search(r"\d", bare) is not None
    if not password:
        return (
            has_digit
            and re.search(r"[A-Za-z]", bare) is not None
            and "://" not in bare
            and not bare.startswith("//")
            and not is_file_path_value(bare)
        )
    mixed_case = bare != bare.lower() and bare != bare.upper()
    return delimited or has_digit or mixed_case or not bare.isalnum()
