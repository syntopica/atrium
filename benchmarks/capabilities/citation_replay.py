"""Measure dependency suggestions on pinned paragraphs outside Atrium."""

import hashlib
import json
from contextlib import closing
from pathlib import Path

from atrium.ingest.to_note_records import to_note_records
from atrium.reviewed.backlinks import backlinks
from atrium.reviewed.dependency_suggestions import dependency_suggestions
from atrium.reviewed.incoming_spans import incoming_spans
from atrium.reviewed.pinned_record import pinned_record
from atrium.session.redact_sensitive_text import redact_sensitive_text
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation
from benchmarks.capabilities.citation_cases import citation_cases


def citation_replay(root: Path) -> dict[str, int]:
    """Require the proposed source interval to contain the labeled link."""
    positives = negatives = detected = false_alarms = wrong_reason = 0
    for source, dest, paragraph, marker, expected in citation_cases(root):
        with closing(open_store(Path(":memory:"))) as db:
            for path, text in ((source, paragraph), (dest, "Destination")):
                note = {
                    "path": path,
                    "text": text,
                    "sha256": hashlib.sha256(text.encode()).hexdigest(),
                }
                rows = list(to_note_records(note))
                write_conversation(db, path, rows)
            pin = (rows[0].record_id, rows[0].source_sha256)
            menu = backlinks(db, pin, source.split("/")[0], 1)
            destination, _ = pinned_record(db, *pin)
            targets = []
            for entry in menu["backlinks"]:
                chunk, _ = pinned_record(db, entry["record_id"], entry["revision"])
                text = redact_sensitive_text(chunk.text)
                for start, end in incoming_spans(db, destination, source, text, set()):
                    if text[start:end] == marker:
                        targets.append((chunk.record_id, start, end))
            if len(targets) != 1:
                raise ValueError(f"Unresolved fixture in {source}")
            key, start, end = targets[0]
            reasons = [
                span["reason"]
                for item in dependency_suggestions(db, pin, menu)
                for span in item["spans"]
                if key == item["record_id"] and span["start"] <= start and end <= span["end"]
            ]
            positives += expected is not None
            negatives += expected is None
            detected += expected in reasons
            false_alarms += expected is None and bool(reasons)
            wrong_reason += expected is not None and bool(reasons) and expected not in reasons
    return {
        "positive": positives,
        "matched": detected,
        "negative": negatives,
        "false_alarms": false_alarms,
        "wrong_reason": wrong_reason,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Parent of the tadu and codeality Git checkouts")
    print(json.dumps(citation_replay(parser.parse_args().root)))
