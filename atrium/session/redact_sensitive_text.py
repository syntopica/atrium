"""The archive's redaction policy, applied to a record before it is written."""

import re

from atrium.session.redact_assigned_secrets import redact_assigned_secrets
from atrium.session.redact_basic_authorization import redact_basic_authorization
from atrium.session.redact_credential_flags import redact_credential_flags
from atrium.session.redact_curl_user_passwords import redact_curl_user_passwords
from atrium.session.redact_database_passwords import redact_database_passwords
from atrium.session.redact_environment_secret_assignments import (
    redact_environment_secret_assignments,
)
from atrium.session.redact_inline_private_keys import redact_inline_private_keys
from atrium.session.redact_labelled_inline_secrets import redact_labelled_inline_secrets
from atrium.session.redact_markdown_table_secrets import redact_markdown_table_secrets
from atrium.session.redact_named_secrets import redact_named_secrets
from atrium.session.redact_private_key_blocks import redact_private_key_blocks
from atrium.session.redact_sshpass_passwords import redact_sshpass_passwords
from atrium.session.token_left_edge import TOKEN_LEFT_EDGE
from atrium.session.token_right_edge import TOKEN_RIGHT_EDGE
from atrium.session.vendor_token_patterns import VENDOR_TOKEN_PATTERNS

_TOKEN_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(rf"[Bb]{TOKEN_LEFT_EDGE}(?i:earer)\s+(?!\[REDACTED:)\S{{16,}}"),
        "Bearer [REDACTED:token]",
    ),
    (
        re.compile(rf"A{TOKEN_LEFT_EDGE}(?:KIA|SIA)[A-Z0-9]{{16}}{TOKEN_RIGHT_EDGE}"),
        "[REDACTED:aws-access-key]",
    ),
    (re.compile(rf"g{TOKEN_LEFT_EDGE}h[oprsu]_[A-Za-z0-9]{{20,}}"), "[REDACTED:token]"),
    (re.compile(rf"s{TOKEN_LEFT_EDGE}k-[A-Za-z0-9_-]{{20,}}"), "[REDACTED:token]"),
    (re.compile(rf"x{TOKEN_LEFT_EDGE}ox[baprs]-[A-Za-z0-9-]{{10,}}"), "[REDACTED:token]"),
    # No left edge: the scheme stays whatever touches it. The bound keeps `://` runs linear.
    (
        re.compile(r"(?<=[A-Za-z0-9+.-])://(?!\[REDACTED:)[^\s@]{1,4096}@"),
        "://[REDACTED:credentials]@",
    ),
]


def redact_sensitive_text(text: str) -> str:
    r"""Return ``text`` with keys, assigned secrets and known tokens redacted.

    A session record is written from the model's own words, not from the
    archive, so it would otherwise bypass the exporter's `redactSensitiveText`
    and index a credential verbatim. The exporter's patterns and markers, then what
    it does not know yet: quoted and lowercase names, short labels, command and
    header credentials, vendor shapes and wider token edges.

    A literal ``\n``, ``\t`` or ``\r`` also starts a name, a flag or a command: a first
    pass marks an edge there, and the second reads the text as written, where ``\token``
    is ``token``.
    """

    def apply_rules(text: str) -> str:
        text = redact_private_key_blocks(text)
        text = redact_markdown_table_secrets(text)
        text = redact_named_secrets(text)
        text = redact_assigned_secrets(text)
        text = redact_labelled_inline_secrets(text)
        text = redact_environment_secret_assignments(text)
        text = redact_inline_private_keys(text)
        text = redact_basic_authorization(text)
        text = redact_curl_user_passwords(text)
        text = redact_credential_flags(text)
        text = redact_database_passwords(text)
        text = redact_sshpass_passwords(text)
        for pattern, replacement in [*_TOKEN_PATTERNS, *VENDOR_TOKEN_PATTERNS]:
            text = pattern.sub(replacement, text)
        return text

    # NUL is no word character and ends a value; only the marks put here are taken out.
    name = r"--|curl[ \t]|[^\W\d][\w.-]{0,32}(?: [\w.-]{1,32}){0,4}[ \t]{0,8}[:=]"
    marked = re.sub(rf"\\[ntr](?={name})", "\\g<0>\0", text)
    if marked != text:
        text = re.sub(r"(\\[ntr])\0", r"\1", apply_rules(marked))
    return apply_rules(text)
