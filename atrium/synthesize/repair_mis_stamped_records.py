"""Re-key records whose stamp claims a rule their ids do not follow."""

import json
from pathlib import Path
from typing import Any

from atrium.synthesize.apply_rekey_moves import apply_rekey_moves
from atrium.synthesize.hold_rekey_lock import hold_rekey_lock
from atrium.synthesize.qualify_event_id import qualify_event_id
from atrium.synthesize.rekey_synthesis_record import rekey_synthesis_record


def repair_mis_stamped_records(
    registry: Path, archive: Path, *, apply: bool = False
) -> dict[str, Any]:
    """Find records the stamp calls current whose ids the archive does not hold.

    `event_id_schema` used to be written from the code's own constant, so a
    synthesis pass running against a not-yet-upgraded archive stamped 2 onto
    schema 1 ids. The stamp-based re-key then skipped precisely those records,
    leaving synthesis that cites events no conversation contains -- memory that
    answers and cannot be checked.

    So this pass does not trust the stamp. It asks the archive: if a record's
    ids are absent from its conversation but qualifying them makes every one
    present, the record is mis-stamped and is re-keyed. A record whose ids are
    absent under both rules is left alone and reported -- that is a different
    fault, and guessing at it would destroy the evidence.
    """
    intact = unexplained = 0
    moves = []
    with hold_rekey_lock(registry):
        by_conversation: dict[str, list[tuple[Path, dict[str, Any]]]] = {}
        for path in sorted((registry / "records").glob("*.json")):
            record = json.loads(path.read_text(encoding="utf-8"))
            by_conversation.setdefault(record["conversation_id"], []).append((path, record))

        with archive.open(encoding="utf-8") as handle:
            handle.readline()
            for line in handle:
                conversation = json.loads(line)
                entries = by_conversation.get(conversation["id"])
                if entries is None:
                    continue
                present = {event.get("id") for event in conversation.get("events") or []}
                for path, record in entries:
                    cited = record["event_ids"]
                    if all(member in present for member in cited):
                        intact += 1
                        continue
                    qualified = [qualify_event_id(record["conversation_id"], m) for m in cited]
                    if not all(member in present for member in qualified):
                        unexplained += 1
                        continue
                    # Re-key from the record as it truly is, so drop the stamp that
                    # lied rather than asking the re-key to distrust it.
                    rekeyed = rekey_synthesis_record({**record, "event_id_schema": 1})
                    moves.append((path, record, rekeyed))
        report = apply_rekey_moves(registry, moves, apply=apply)
    report["repaired"] = report.pop("moved")
    return {**report, "intact": intact, "unexplained": unexplained, "applied": apply}
