r"""Where a token of known length ends: ``\b`` refused one followed by an underscore."""

TOKEN_RIGHT_EDGE = r"(?![A-Za-z0-9])"  # noqa: S105 -- a regex edge, not a password
