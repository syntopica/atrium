"""Tell the operator which recorded episodes cannot show that they were edited."""

from collections.abc import Mapping


def report_unhashed_episodes(done_episodes: Mapping[str, set[str]]) -> None:
    """Print the count of episodes recorded only without a content hash, if any."""
    unhashed = sum(hashes == {""} for hashes in done_episodes.values())
    if unhashed:
        print(
            f"  {unhashed} recorded episodes carry no content hash; "
            "an edit that keeps their event ids is not detected"
        )
