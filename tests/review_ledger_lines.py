"""Review decisions as ledger lines."""

import json


def review_ledger_lines(*decisions):
    return "".join(
        json.dumps({"record_id": record_id, "event": event}) + "\n"
        for record_id, event in decisions
    ).encode()
