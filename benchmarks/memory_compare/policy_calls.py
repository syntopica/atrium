"""Interleave independent changes on the same connection and frozen vector."""

import hashlib
import json
import random
import time

from atrium.context.retrieve_context import retrieve_context
from benchmarks.memory_compare.trial_policies import TRIAL_POLICIES


def policy_calls(questions, scopes, connection, output, **settings):
    """Use only the workspace during retrieval. Judge the excerpt the agent saw."""
    randomizer = random.Random(20261021)
    with output.open("x") as handle:
        for question, workspace in zip(questions, scopes, strict=True):
            for name in randomizer.sample(list(TRIAL_POLICIES), len(TRIAL_POLICIES)):
                row = {
                    "id": question["id"],
                    "backend": name,
                    "split": "blind",
                    "warnings": [],
                    "error": None,
                    "record_ids": [],
                    "excerpts": {},
                    "text_chars": 0,
                }
                started = time.perf_counter()
                try:
                    answer = retrieve_context(
                        connection,
                        question["question"],
                        workspace=workspace,
                        policy=TRIAL_POLICIES[name],
                        **settings,
                    )
                    row["warnings"] = answer["warnings"]
                    row["abstained"] = answer.get("abstained")
                    if answer["index_status"] != "ready":
                        raise RuntimeError("unavailable snapshot")
                except (RuntimeError, ValueError, OSError) as exc:
                    row["error"] = type(exc).__name__
                row["elapsed_ms"] = (time.perf_counter() - started) * 1000
                if row["error"] is None:
                    row["text_chars"] = answer["text_chars"]
                    for item in answer["evidence"]:
                        rid, text = item["record_id"], item["text"]
                        key = hashlib.sha256(json.dumps([rid, text]).encode()).hexdigest()
                        row["record_ids"].append(key)
                        row["excerpts"][key] = [rid, text]
                handle.write(json.dumps(row) + "\n")
                handle.flush()
