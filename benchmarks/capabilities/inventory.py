"""Reconstruct the local regression inventory without persisting passage bodies."""

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any


def inventory(folder: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Check all three digests before using any material for scoring."""
    queries = (folder / "questions.json").read_bytes()
    selectors = (folder / "selectors.json").read_bytes()
    if (
        hashlib.sha256(queries).hexdigest()
        != "7a6b1e2e2ac695b83951f19a1c092cb0e5dfb45a1d833423a825eea355879bda"
        or hashlib.sha256(selectors).hexdigest()
        != "3977b8b5e7597b125c52727d5cfe90d3e51d93802ecc0aaea9d389db85193b22"
    ):
        raise ValueError("Unexpected input manifest")
    items = json.loads(selectors)
    for item in items:
        key, name = item["source"].split(":", 1)
        args = ["-s", "--format=%B", key] if name == "commit" else [item["source"]]
        result = subprocess.run(
            ["git", "-C", "../" + item["project"], "show", *args], capture_output=True, check=False
        )
        if result.returncode:
            raise ValueError("Frozen source unavailable")
        start, end = item["text"]
        item["text"] = result.stdout.decode()[start:end]
    data = (json.dumps(items, ensure_ascii=False, indent=2) + "\n").encode()
    if (
        hashlib.sha256(data).hexdigest()
        != "0ec044802a6bd5fc3ff11fd13354971549c2b72c4253cfd9f1c868b360e47c78"
    ):
        raise ValueError("Unexpected reconstructed inventory")
    return items, json.loads(queries)
