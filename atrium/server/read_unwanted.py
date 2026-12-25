"""What the source told the server to keep out."""

from collections.abc import Mapping
from pathlib import Path

from atrium.erase.erased_conversations_file import erased_conversations_file
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.forget.forgotten_ids import forgotten_ids
from atrium.review.review_ledger_file import review_ledger_file
from atrium.review.review_states import review_states
from atrium.server.read_applied_reviews import read_applied_reviews


def read_unwanted(data: Path) -> tuple[frozenset[str], frozenset[str], Mapping[str, str]]:
    """Return the forgotten record ids, the excluded conversations and the review decisions."""
    environ = {"ATRIUM_STATE": str(data)}
    forgotten = forgotten_ids(forget_ledger_file(environ))
    listed = erased_conversations_file(data)
    excluded = listed.read_text(encoding="utf-8").split("\n") if listed.exists() else []
    # The applied decisions, so only apply_reviews moves the index to a newer one. Unknown ones
    # are not "none": the ledger keeps a withdrawn record out, and apply_reviews, finding no
    # readable file, indexes every hosted record again, so no write made meanwhile can stay.
    applied = read_applied_reviews(data)
    reviews = applied if applied is not None else review_states(review_ledger_file(environ))
    return forgotten, frozenset(filter(None, excluded)), reviews
