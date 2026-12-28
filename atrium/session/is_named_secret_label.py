"""Tell whether a key name or a prose label ends by naming a credential."""

import re

from atrium.session.credential_label_suffixes import CREDENTIAL_LABEL_SUFFIXES
from atrium.session.is_inline_secret_label import is_inline_secret_label
from atrium.session.is_password_variable_name import is_password_variable_name
from atrium.session.is_secret_table_label import is_secret_table_label
from atrium.session.split_name_words import split_name_words


def is_named_secret_label(label: str) -> bool:
    """Judge the last identifier of ``label``, or the whole label when it is prose.

    ``token_count`` and ``clave_primaria`` name something else: in an identifier the
    credential word has to come last.
    """
    tokens = label.split()
    if is_password_variable_name(tokens[-1]):
        return True
    # "export db_password" ends in an identifier; "Contraseña MySQL" is prose.
    if len(tokens) > 1 and not re.search(r"[_-]|^[a-z]+[A-Z]", tokens[-1]):
        return is_inline_secret_label(label)
    words = split_name_words(tokens[-1])[-5:]
    if not words:
        return False
    if words[-1].casefold() in ("key", "keys"):
        return is_inline_secret_label(" ".join(words))
    return (
        is_secret_table_label(words[-1])
        or " ".join(words[-2:]).casefold() in CREDENTIAL_LABEL_SUFFIXES
    )
