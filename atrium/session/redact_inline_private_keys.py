"""Replace each private key written inline between its BEGIN and END markers."""

import re

from atrium.session.is_private_key_material import is_private_key_material
from atrium.session.leading_key_material_length import leading_key_material_length
from atrium.session.redact_key_material_runs import redact_key_material_runs

_BEGIN = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")
_END = re.compile(r"-----END [A-Z0-9 ]*PRIVATE KEY-----")
_MARKER = "[REDACTED:private-key]"


def redact_inline_private_keys(text: str) -> str:
    """Pair each BEGIN with the next END and redact the key between, failing closed.

    When only key material lies between the whole key goes; otherwise, and when
    no END follows, the key runs after the marker go and the prose stays. Same
    rule as scribe's `redactInlinePrivateKeys`.
    """
    pieces: list[str] = []
    done = 0
    end = _END.search(text)
    while (begin := _BEGIN.search(text, done)) is not None:
        body = begin.end()
        # The END found last is still the next one; searching per BEGIN was quadratic.
        if end is not None and end.start() < body:
            end = _END.search(text, body)
        if end is not None and is_private_key_material(text[body : end.start()]):
            pieces += [text[done : begin.start()], _MARKER]
            done = end.end()
            continue
        stop = body + leading_key_material_length(text, body) if end is None else end.start()
        pieces += [text[done:body], redact_key_material_runs(text[body:stop])]
        done = stop
    return "".join(pieces) + text[done:]
