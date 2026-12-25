"""Text another agent wrote, made safe to show in a terminal."""


def escaped_text(text: str) -> str:
    """Write out every character that is not printable, newlines and bidi marks included."""
    return "".join(
        c if c.isprintable() else c.encode("unicode_escape").decode("ascii") for c in text
    )
