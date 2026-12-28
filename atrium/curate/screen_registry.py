"""Read every synthesis record once and produce distinct claim candidates."""

import hashlib
from collections import Counter
from functools import partial
from pathlib import Path
from typing import Any

from atrium.curate.candidate_identity import candidate_identity
from atrium.curate.claim_candidate import ClaimCandidate
from atrium.curate.excluded_conversations import excluded_conversations
from atrium.curate.normalized_claim import normalized_claim
from atrium.curate.record_facts import record_facts
from atrium.curate.runtime_debris import runtime_debris
from atrium.curate.screening_report import ScreeningReport
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.forget.forgotten_ids import forgotten_ids
from atrium.ingest.unerased_records import unerased_records
from atrium.review.review_ledger_file import review_ledger_file
from atrium.review.review_states import review_states
from atrium.review.reviewed_role import reviewed_role
from atrium.synthesize.claim_fingerprint import claim_fingerprint
from atrium.synthesize.is_eligible_synthesis import is_eligible_synthesis
from atrium.synthesize.read_chosen_records import read_chosen_records


def screen_registry(registry: Path) -> ScreeningReport:
    """Flatten the registry's facts into distinct candidates, no model involved.

    This is the whole of stage one: deterministic, quota-free, and the only
    pass that reads all 45,900 records. Everything downstream works from the
    ledger it writes, so the expensive stages never re-read the corpus.
    """
    kept: dict[str, dict[str, Any]] = {}
    quarantined: list[dict[str, str]] = []
    reasons: Counter[str] = Counter()
    records = facts = 0
    reviews = review_states(review_ledger_file())
    # The same winners the index serves: what it refuses must not hide another job.
    eligible = partial(
        is_eligible_synthesis,
        automation=excluded_conversations(registry.parent / "index.sqlite3"),
        forgotten=forgotten_ids(forget_ledger_file()),
        reviews=reviews,
        excluded=set(),
    )
    for record in unerased_records(read_chosen_records(registry, reviews, eligible)).values():
        # A claim from a memory nobody accepted must not be proposed for the brain.
        if reviewed_role(record, reviews) != "synthesis":
            continue
        job_key = record.get("job_key", "")
        records += 1
        authored_at = (record.get("authored_at") or "")[:10]
        source = {
            "job_key": job_key,
            "episode_id": record.get("episode_id", ""),
            "conversation_id": record.get("conversation_id", ""),
            "authored_at": authored_at,
            "revision_sha256": record.get("revision_sha256") or "",
            "claim_sha256": hashlib.sha256(claim_fingerprint(record).encode()).hexdigest(),
            "model": record.get("model_requested", ""),
        }
        for fact in record_facts(record):
            facts += 1
            text = fact.strip()
            reason = runtime_debris(text)
            if reason is not None:
                reasons[reason] += 1
                quarantined.append({"text": text, "reason": reason, "job_key": job_key})
                continue
            normalized = normalized_claim(text)
            identity = candidate_identity(normalized)
            citation = {**source, "fact_sha256": hashlib.sha256(text.encode()).hexdigest()}
            entry = kept.get(identity)
            if entry is None:
                kept[identity] = {
                    "text": text,
                    "normalized": normalized,
                    "first_seen": authored_at,
                    "last_seen": authored_at,
                    "sources": [citation],
                }
                continue
            # One job is one source, however often it repeats the claim.
            if entry["sources"][-1]["job_key"] != job_key:
                entry["sources"].append(citation)
            elif len(text) > len(entry["text"]):
                entry["sources"][-1] = citation
            # The longest phrasing wins the display text: a claim stated twice
            # is usually stated once in full and once in shorthand, and the
            # shorthand is the one that loses its qualifications.
            if len(text) > len(entry["text"]):
                entry["text"] = text
            if authored_at and (not entry["first_seen"] or authored_at < entry["first_seen"]):
                entry["first_seen"] = authored_at
            entry["last_seen"] = max(entry["last_seen"], authored_at)
    candidates = tuple(
        ClaimCandidate(
            candidate_id=identity,
            text=entry["text"],
            normalized=entry["normalized"],
            first_seen=entry["first_seen"],
            last_seen=entry["last_seen"],
            sources=tuple(entry["sources"]),
        )
        for identity, entry in sorted(kept.items())
    )
    return ScreeningReport(
        records=records,
        facts=facts,
        candidates=candidates,
        quarantined=tuple(quarantined),
        reasons=dict(sorted(reasons.items())),
    )
