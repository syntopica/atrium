"""Accept only a complete binary judgment for every frozen passage."""

import hashlib
import json
from pathlib import Path


def judged_passages(directory: Path, judgments: Path) -> dict[str, set[str]]:
    """Allow only label edits and check the private crosswalk against the original sheet."""
    key = json.loads((directory / "crosswalk.json").read_text())
    original = (directory / "review.json").read_bytes()
    if hashlib.sha256(original).hexdigest() != key["sheet_sha256"]:
        raise ValueError("review sheet changed")
    if hashlib.sha256((directory / "manifest.json").read_bytes()).hexdigest() != key["run_sha256"]:
        raise ValueError("judgments belong to another run")
    marked = json.loads(judgments.read_text())
    remaining = dict(key["tickets"])
    good: dict[str, set[str]] = {}
    for item in marked:
        for source in item["sources"]:
            for passage in source:
                decision = passage.get("answer_bearing")
                ticket = passage.get("ticket")
                if type(decision) is not bool or ticket not in remaining:
                    raise ValueError("expected exactly one binary judgment per passage")
                qid, ids = remaining.pop(ticket)
                if decision:
                    good.setdefault(qid, set()).update(ids)
                passage["answer_bearing"] = None
    if remaining or marked != json.loads(original):
        raise ValueError("review content changed or incomplete")
    return good
