"""A claim that describes a retired thing as current is not proposed for a page."""

from atrium.context.retirement import Retirement
from atrium.curate.claim_retirement import claim_retirement

OLDLEDGER = Retirement(("OldLedger",), "2026-09-22", "NewLedger", "brain/business/retired.md")


def test_a_claim_last_seen_before_the_retirement_is_caught() -> None:
    claim = {"text": "Invoices are issued from OldLedger.", "last_seen": "2026-08-01"}
    assert claim_retirement(claim, [OLDLEDGER]) is OLDLEDGER


def test_a_later_claim_and_an_unrelated_one_stay() -> None:
    later = {
        "text": "OldLedger is retired; invoices go through NewLedger.",
        "last_seen": "2026-10-01",
    }
    unrelated = {"text": "Invoices are issued from NewLedger.", "last_seen": "2026-08-01"}
    assert claim_retirement(later, [OLDLEDGER]) is None
    assert claim_retirement(unrelated, [OLDLEDGER]) is None
