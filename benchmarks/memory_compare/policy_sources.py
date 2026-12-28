"""Recover source identity for each distinct excerpt actually served."""

import hashlib
import json
from pathlib import Path


def policy_sources(directory: Path, calls: list[dict], sources: dict) -> dict:
    """Do not credit a result for the unseen part of a truncated passage."""
    wanted = {pair[0] for row in calls for pair in row["excerpts"].values()}
    original = {}
    with (directory / "corpus.jsonl").open() as records:
        for line in records:
            record = json.loads(line)
            if record["record_id"] in wanted:
                original[record["record_id"]] = record["text"]
    budget = 8
    documents = {}
    for row in calls:
        ids = row["record_ids"]
        if len(ids) > budget or len(set(ids)) != len(ids) or set(row["excerpts"]) != set(ids):
            raise ValueError("policy excerpt mismatch")
        for key, (rid, text) in row["excerpts"].items():
            if (
                rid not in sources
                or not text
                or text not in original[rid]
                or hashlib.sha256(json.dumps([rid, text]).encode()).hexdigest() != key
            ):
                raise ValueError("unknown excerpt")
            documents[key] = sources[rid]
    return documents
