"""Compare publication lag and rationale retention on a synthetic task timeline."""

from hashlib import sha256

from atrium.ingest.join_output_parts import join_output_parts
from benchmarks.inspector.passage import Passage


def event_trial() -> dict[str, dict[str, int]]:
    """Check all 24 decisions at their own turn and once at close."""
    events = []
    for turn in range(1, 25):
        body = f"Revision {turn} replaced revision {turn - 1} because check {turn} failed."
        ref = Passage(str(turn), sha256(body.encode()).hexdigest(), 0, len(body))
        events.append((ref, body))
    report = {}
    for name, batch, compact in (
        ("immediate", 1, False),
        ("buffer", 4, False),
        ("close", 24, False),
        ("compact", 4, True),
    ):
        published: dict[Passage, str] = {}
        current = 0
        for turn, (reference, _) in enumerate(events, 1):
            if turn % batch == 0:
                for key, body in events[turn - batch : turn]:
                    published[key] = body
            current += int(reference in published)
        if compact:
            retained: list[str] = []
            for body in reversed(list(published.values())):
                budget = 60
                if len(" ".join([body, *retained]).split()) > budget:
                    break
                retained.insert(0, body)
            rendered = join_output_parts(
                {
                    "title": "Release decisions",
                    "summary": " ".join(retained),
                    "facts": [],
                    "open_ends": [],
                }
            )
        else:
            rendered = join_output_parts(
                {
                    "title": "Release decisions",
                    "summary": "Release changed.",
                    "facts": list(published.values()),
                    "open_ends": [],
                }
            )
        report[name] = {
            "current": current,
            "lost_reasons": sum(text not in rendered for _, text in events),
            "publications": len(events) // batch,
            "review_items": len(retained) if compact else len(published),
            "max_lag_turns": batch - 1,
        }
    return report
