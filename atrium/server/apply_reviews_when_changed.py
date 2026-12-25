"""Apply the decisions when the ledger moved or what was applied is unknown."""

from pathlib import Path

from atrium.review.review_ledger_file import review_ledger_file
from atrium.server.apply_reviews import apply_reviews
from atrium.server.apply_when_changed import apply_when_changed
from atrium.server.read_applied_reviews import read_applied_reviews


def apply_reviews_when_changed(data: Path) -> None:
    """Call ``apply_reviews``, also when ``reviewed.json`` was lost under an unchanged ledger."""
    if read_applied_reviews(data) is None:
        (data / "applied-reviews").unlink(missing_ok=True)
    ledger = review_ledger_file({"ATRIUM_STATE": str(data)})
    apply_when_changed(data, "reviews", [ledger], apply_reviews)
