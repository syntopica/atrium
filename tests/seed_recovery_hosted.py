"""Give the server one pending delivery in addition to three received statements."""

from hosted_memory import remembered, session_key

from atrium.commands.run_ingest_synthesis import run_ingest_synthesis
from atrium.forget.append_ledger import append_ledger
from atrium.review.review_ledger_file import review_ledger_file


def seed_recovery_hosted(computer, server):
    computer.connect(server)
    assert not computer.sync().refused
    key = session_key(server)
    accepted = remembered(server, key)["record_id"]
    withdrawn = remembered(server, key, summary="The ladder is in the yard.")["record_id"]
    remembered(server, key, summary="The paint is drying.")
    assert computer.sync().received == 3
    append_ledger(
        review_ledger_file(),
        [
            {"event": "accept", "record_id": accepted},
            {"event": "accept", "record_id": withdrawn},
            {"event": "withdraw", "record_id": withdrawn},
        ],
    )
    assert run_ingest_synthesis(computer.index) == 0
    assert not computer.sync().refused
    remembered(server, key, summary="The lantern is on the wall.")
