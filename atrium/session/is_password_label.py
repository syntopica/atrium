"""Tell a label that names a password, which needs no digits, from a key or token name."""

from atrium.session.credential_label_prefixes import CREDENTIAL_LABEL_PREFIXES
from atrium.session.split_name_words import split_name_words


def is_password_label(label: str) -> bool:
    """Whether the label ends in a password word, or opens with a Spanish one."""
    words = [word.casefold() for word in split_name_words(label)]
    return words[-1] in ("password", "passwd", "passphrase", *CREDENTIAL_LABEL_PREFIXES) or (
        words[0] in CREDENTIAL_LABEL_PREFIXES
    )
