r"""Where a prefixed token may start: anywhere but in the middle of a word.

``\b`` missed a token glued to an escape (``\n``, ``%20``, ``=3D``, ``\x0a``, an ANSI colour
code), to an underscore, to a word that ``${KEY:+set}$KEY`` prints before the key, or to the
``&4s`` of a Google URL. It goes right after the token's first character, which each
lookbehind skips with its last ``.``: a pattern that opens with a literal is scanned fast.
"""

TOKEN_LEFT_EDGE = (
    r"(?:(?<![A-Za-z0-9].)"  # noqa: S105 -- a regex edge, not a password
    r"|(?<=\\[ntr].)"
    r"|(?<=%[0-9A-Fa-f]{2}.)"
    r"|(?<==[0-9A-F]{2}.)"
    r"|(?<=\\x[0-9A-Fa-f]{2}.)"
    r"|(?<=\\u[0-9A-Fa-f]{4}.)"
    r"|(?<=[\[;]m.)|(?<=[\[;]\dm.)|(?<=[\[;]\d\dm.)|(?<=[\[;]\d{3}m.)"
    r"|(?<=(?<![A-Za-z0-9])set.)|(?<=(?<![A-Za-z0-9])SET.)|(?<=\\[ntr]set.)|(?<=\\[ntr]SET.)"
    r"|(?<=(?<![A-Za-z0-9])yes.)|(?<=\\[ntr]yes.)"
    r"|(?<=(?<![A-Za-z0-9])present.)|(?<=\\[ntr]present.)"
    r"|(?<=(?<![A-Za-z0-9])ok.)|(?<=\\[ntr]ok.)"
    r"|(?<=[?&!]\ds.)|(?<=[?&!]\d\ds.))"
)
