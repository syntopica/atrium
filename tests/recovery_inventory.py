"""Fingerprint the drill's independent inputs before any copy or rebuild."""

from hashlib import sha256


def recovery_inventory(root):
    paths = [
        "archive.jsonl",
        "notes/*.md",
        "state/workspace-aliases.json",
        "state/sync/held-back.txt",
        "state/sync/state.json",
        "server/server.json",
        "server/keys.jsonl",
        "server/hosted.jsonl",
        "server/receipts/*.json",
        "server/pages/**/*.md",
    ]
    for side in ("state", "server"):
        paths.extend(
            f"{side}/{name}"
            for name in (
                "synthesis/records/*.json",
                "synthesis/active-recipe.json",
                "forget/ledger.jsonl",
                "review/ledger.jsonl",
                "erased-conversations.txt",
            )
        )
    return {
        path.relative_to(root): (path.stat().st_size, sha256(path.read_bytes()).hexdigest())
        for pattern in paths
        for path in root.glob(pattern)
    }
