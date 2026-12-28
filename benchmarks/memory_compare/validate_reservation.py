"""Check author-supplied project, time, source and paraphrase boundaries."""

import re
from datetime import UTC, datetime

from atrium.gaps.normalized_question import normalized_question
from atrium.session.redact_sensitive_text import redact_sensitive_text


def validate_reservation(rows: list[dict], prior: list[str]) -> None:
    """Fail closed on ambiguous assignments or overlap between study arms."""
    if (
        not isinstance(prior, list)
        or not prior
        or any(not isinstance(q, str) or not q.strip() for q in prior)
    ):
        raise ValueError("supply the available prior question inventory")
    known = {normalized_question(q) for q in prior}
    owners: dict[tuple[str, str], str] = {}
    times: dict[str, list[datetime]] = {"calibration": [], "validation": []}
    fields = {"split", "project", "family", "observed", "question"}
    for row in rows:
        if (
            not isinstance(row, dict)
            or set(row) != fields | {"revisions"}
            or any(not isinstance(row[k], str) or not row[k].strip() for k in fields)
        ):
            raise ValueError("expected an unlabeled question with complete provenance")
        split = row["split"]
        instant = datetime.fromisoformat(row["observed"])
        if split not in times or instant.utcoffset() is None:
            raise ValueError("expected a known split and an offset-aware observation")
        times[split].append(instant.astimezone(UTC))
        question = row["question"]
        key = normalized_question(question)
        if key in known or redact_sensitive_text(question) != question:
            raise ValueError("duplicate or sensitive question")
        known.add(key)
        revisions = row["revisions"]
        if (
            not isinstance(revisions, list)
            or not revisions
            or any(not isinstance(r, str) or not re.fullmatch("[0-9a-f]{64}", r) for r in revisions)
        ):
            raise ValueError("supply source or negative-scope revision digests")
        keys = [(field, normalized_question(row[field])) for field in ("project", "family")]
        keys.extend(("revision", revision) for revision in revisions)
        if any(owners.setdefault(item, split) != split for item in keys):
            raise ValueError("project, family or revision shared across splits")
    if not all(times.values()) or max(times["calibration"]) >= min(times["validation"]):
        raise ValueError("calibration must strictly precede validation")
