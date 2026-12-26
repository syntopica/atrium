"""Redact the credentials of an ``Authorization: Basic`` header."""

import re


def redact_basic_authorization(text: str) -> str:
    """Cover the header plain or as a quoted JSON key, in any case.

    An all-lowercase word after ``Basic`` is prose: base64 of ``user:password`` never is.
    """
    header = re.compile(
        r"((?i:authorization(?:\\*[\"'])?[ \t]*[:=][ \t]*(?:\\*[\"'])?[ \t]*basic[ \t]+))"
        r"(?=[a-z]*[A-Z0-9+/=_-])[A-Za-z0-9+/=_-]{8,}"
    )
    return header.sub(r"\g<1>[REDACTED:token]", text)
