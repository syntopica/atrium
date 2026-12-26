"""Whether the registry already covers an episode at its current content."""

from collections.abc import Mapping


def is_episode_done(done: Mapping[str, set[str]], episode_id: str, content_hash: str) -> bool:
    """``done`` maps episode id to the content hashes recorded for it.

    A record made before the hash was stored contributes "". With nothing else
    for its episode it counts as current, so that adopting the hash never pays
    for the whole corpus again.
    """
    hashes = done.get(episode_id)
    if hashes is None:
        return False
    hashed = hashes - {""}
    return not hashed or content_hash in hashed
