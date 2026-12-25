"""Group encoded items into request bodies the server accepts."""

from collections.abc import Callable, Iterable, Iterator


def batch_items(
    items: Iterable[tuple[str, bytes]], too_large: Callable[[str], None]
) -> Iterator[list[tuple[str, bytes]]]:
    """Yield batches of at most 200 items and 2 MiB.

    A larger item goes alone when it fits the server's 4 MiB, less the room of
    its wrapper; otherwise ``too_large`` receives its name.
    """
    batch: list[tuple[str, bytes]] = []
    size = 0
    for name, encoded in items:
        if len(encoded) > 4 * 1024 * 1024 - 64:
            too_large(name)
            continue
        if batch and (len(batch) == 200 or size + len(encoded) > 2 * 1024 * 1024):  # noqa: PLR2004
            yield batch
            batch, size = [], 0
        batch.append((name, encoded))
        size += len(encoded) + 1
    if batch:
        yield batch
