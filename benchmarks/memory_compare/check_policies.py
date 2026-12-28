"""Verify the frozen experimental settings before judging a policy run."""

import hashlib
from dataclasses import asdict
from pathlib import Path

from benchmarks.memory_compare.trial_policies import TRIAL_POLICIES


def check_policies(directory: Path, manifest: dict) -> None:
    """Reject altered thresholds or substituted controls."""
    expected = {k: asdict(v) for k, v in TRIAL_POLICIES.items()}
    # Older frozen runs predate the optional history reservation.
    legacy = {
        k: {field: value for field, value in settings.items() if field != "reserve_history"}
        for k, settings in expected.items()
        if not settings["reserve_history"]
    }
    if manifest["protocol"]["policies"] not in (expected, legacy):
        raise ValueError("policy settings changed")
    if (
        hashlib.sha256((directory / "controls.json").read_bytes()).hexdigest()
        != manifest["hashes"]["controls.json"]
    ):
        raise ValueError("controls changed")
