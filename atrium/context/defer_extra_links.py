"""Give the first supporting link of each root priority over its siblings."""

from atrium.retrieve.hit import Hit


def defer_extra_links(
    candidates: list[tuple[Hit, str, str | None]],
) -> list[tuple[Hit, str, str | None]]:
    """Keep the original order within both groups and fill unused slots with siblings."""
    parents: set[str] = set()
    first = []
    rest = []
    for item in candidates:
        parent = item[2]
        if parent is not None and parent in parents:
            rest.append(item)
        else:
            first.append(item)
            if parent is not None:
                parents.add(parent)
    return first + rest
