"""Whether a value may be the path of a page inside its folder."""


def valid_page_path(value: object) -> bool:
    """Accept a relative `.md` path with no hidden, empty or climbing part."""
    if not isinstance(value, str) or not value.endswith(".md"):
        return False
    if not value.isprintable() or "\\" in value:  # NUL and lone surrogates are not printable
        return False
    if len(value.encode()) > 1024:  # noqa: PLR2004 -- one long path would fail its whole batch
        return False
    parts = value.split("/")
    # A folder named like a page would block that page's file.
    return (
        all(
            part
            and not part.startswith(".")
            and part != "node_modules"
            and len(part.encode()) <= 200  # noqa: PLR2004 -- file names end at 255 bytes
            for part in parts
        )
        and not any(part.endswith(".md") for part in parts[:-1])
    )
