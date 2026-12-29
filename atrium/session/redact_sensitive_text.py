"""The archive's redaction policy, applied to a record before it is written."""

from atrium.session.redact_sensitive_text_once import redact_sensitive_text_once
from atrium.session.redaction_pass_limit import REDACTION_PASS_LIMIT


def redact_sensitive_text(text: str) -> str:
    """Return ``text`` with keys, assigned secrets and known tokens redacted.

    A session record is written from the model's own words, not from the
    archive, so it would otherwise bypass the exporter's `redactSensitiveText`
    and index a credential verbatim. The exporter's patterns and markers, then what
    it does not know yet: quoted and lowercase names, short labels, command and
    header credentials, vendor shapes and wider token edges.

    A marker is an edge, so a token glued to one just hidden shows only on the next
    pass: passes repeat until one changes nothing, and redacting again changes nothing.
    """
    for _ in range(REDACTION_PASS_LIMIT):
        redacted = redact_sensitive_text_once(text)
        if redacted == text:
            break
        text = redacted
    return text
