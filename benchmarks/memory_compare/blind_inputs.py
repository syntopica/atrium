"""Read only complete blind runs whose frozen inputs still match."""

import hashlib
import json
from pathlib import Path

from benchmarks.memory_compare.check_policies import check_policies
from benchmarks.memory_compare.comparison_backends import COMPARISON_BACKENDS
from benchmarks.memory_compare.policy_sources import policy_sources
from benchmarks.memory_compare.trial_policies import TRIAL_POLICIES
from benchmarks.memory_compare.verify_snapshot import verify_snapshot


def blind_inputs(directory: Path) -> tuple[dict, list[dict], dict]:
    """Check all paired calls and corpus integrity before pooling or scoring."""
    manifest = json.loads((directory / "manifest.json").read_text())
    budget = 8
    if manifest["protocol"].get("judging") != "blind" or manifest["protocol"]["k"] != budget:
        raise ValueError("expected a blind eight-record comparison")
    for name in ("questions.json", "queries.npy", "results.jsonl", "question_hashes.json"):
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != manifest["hashes"][name]:
            raise ValueError("blind run inputs changed")
    trial = "policies" in manifest["protocol"]
    if trial:
        check_policies(directory, manifest)
    hashes = json.loads((directory / "question_hashes.json").read_text())
    if hashes["blind"] != manifest["hashes"]["questions.json"]:
        raise ValueError("questions changed after freezing")
    documents = verify_snapshot(directory, manifest)
    frozen = json.loads((directory / "questions.json").read_text())
    questions = {row["id"]: row["question"] for row in frozen}
    if not questions or len(questions) != len(frozen):
        raise ValueError("invalid question set")
    names = tuple(TRIAL_POLICIES) if trial else COMPARISON_BACKENDS
    pending = {(qid, name) for qid in questions for name in names}
    calls = []
    for line in (directory / "results.jsonl").read_text().splitlines():
        row = json.loads(line)
        key = row["id"], row["backend"]
        if row["split"] != "blind" or key not in pending or "rank" in row:
            raise ValueError("unexpected, duplicated or pre-scored call")
        pending.remove(key)
        ids = row["record_ids"]
        if not isinstance(ids, list) or (not trial and any(rid not in documents for rid in ids)):
            raise ValueError("unknown passage in result journal")
        if row["error"] and ids:
            raise ValueError("a failed backend cannot earn credit")
        calls.append(row)
    if pending:
        raise ValueError("missing backend call")
    return questions, calls, policy_sources(directory, calls, documents) if trial else documents
