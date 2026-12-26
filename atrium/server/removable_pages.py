"""Which omitted pages a page list is allowed to remove."""

from collections import Counter


def removable_pages(
    held: set[str], listed: set[str], providers: list[str] | None, confirm_removal: bool
) -> tuple[list[str], int]:
    """Return the pages to remove and, when confirmation is needed, how many it would take.

    A list is complete only for ``providers``, or, from a client that does not
    send them, for those it names at least one page of. Omitted pages of any
    other provider are kept: omission is not proof of deletion. An old client's
    confirmation still covers everything it omits, a new one's only what it
    covered.
    """
    omitted = sorted(held - listed)
    covered = set(providers) if providers is not None else {name.split("/")[0] for name in listed}
    inside = [name for name in omitted if name.split("/")[0] in covered]
    confirmed = omitted if providers is None else inside
    if confirm_removal:
        return confirmed, 0
    totals = Counter(name.split("/")[0] for name in held)
    lost = Counter(name.split("/")[0] for name in inside)
    # An old client's omissions also count together, so it is still asked as before.
    many = providers is None and len(omitted) * 10 > len(held)
    if many or any(count * 10 > totals[provider] for provider, count in lost.items()):
        return [], len(confirmed)
    return inside, 0
