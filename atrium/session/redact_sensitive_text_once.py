"""One pass of the archive's redaction rules over a text."""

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


def redact_sensitive_text_once(text: str) -> str:
    r"""Apply every rule once; a token glued to one just hidden stays for the next pass.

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

    # NUL is no word character and ends a value.
    name = r"--|curl[ \t]|[^\W\d][\w.-]{0,32}(?: [\w.-]{1,32}){0,4}[ \t]{0,8}[:=]"
    marked = re.sub(rf"\\[ntr](?={name})", "\\g<0>\0", text)
    if marked != text:
        # A redaction may take an escape and leave its mark, so every NUL goes.
        text = apply_rules(marked).replace("\0", "")
    return apply_rules(text)
