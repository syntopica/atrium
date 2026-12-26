"""The `forget` handler of the atrium CLI."""

import json
from contextlib import ExitStack
from datetime import UTC, datetime
from pathlib import Path

from atrium.erase.hold_locks import hold_locks
from atrium.forget.append_ledger import append_ledger
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.forget.forget_selection import ForgetSelection
from atrium.forget.selected_forget_plan import selected_forget_plan
from atrium.review.decision_lock import decision_lock


def run_forget(
    index: Path,
    state: Path,
    selection: ForgetSelection,
    *,
    apply: bool,
) -> int:
    """Forget what the retirement or echo rule selects, or restore a selection.

    Reports first and writes only with ``apply``, holding the refresh lock so
    no ingest reads the ledger mid-append. Nothing leaves the index here: the
    next ingest turns ledgered records away and the conversation's rows are
    rewritten through the ordinary reconciliation path.
    """
    ledger = forget_ledger_file()
    today = datetime.now(UTC).date().isoformat()
    try:
        with ExitStack() as locks:
            if apply:
                locks.enter_context(hold_locks([state / "refresh.lock"]))
                locks.enter_context(decision_lock(state))
            events, report = selected_forget_plan(index, state, ledger, today, selection)
            if apply:
                append_ledger(ledger, events)
                report["applied"] = True
    except BlockingIOError:
        print("refused: a refresh holds the instance; run again after it")
        return 3
    except ValueError as error:
        print(f"refused: {error}")
        return 2
    report["ledger"] = str(ledger)
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    if apply and events:
        print("takes effect at the next ingest; until then the index still serves these records")
    return 0
