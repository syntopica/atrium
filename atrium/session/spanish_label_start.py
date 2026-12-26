"""Start a label at its Spanish credential noun, which the name opens with."""

import re

from atrium.session.credential_label_prefixes import CREDENTIAL_LABEL_PREFIXES


def spanish_label_start(label: str) -> str:
    """Return ``label`` from its first noun such as ``Contraseña``, or whole without one.

    After another credential the words before the separator may be ``V Contraseña``:
    ``V`` ends what came before and is not part of the name.
    """
    noun = re.search(
        rf"(?i)(?<!\S)(?:{'|'.join(CREDENTIAL_LABEL_PREFIXES)}|token(?= (?:de|del|api|para)\b))"
        r"(?!\S)",
        label,
    )
    return label[noun.start() :] if noun else label
