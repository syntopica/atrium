"""The four small files from which a server applies this computer's decisions."""

import json
import sqlite3
from pathlib import Path

from atrium.erase.read_erased import read_erased
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.review.review_ledger_file import review_ledger_file
from atrium.store.read_excluded_conversations import read_excluded_conversations
from atrium.sync.read_complete_lines import read_complete_lines
from atrium.synthesize.read_recipe_priority import read_recipe_priority


def source_files(connection: sqlite3.Connection, state: Path) -> dict[str, bytes]:
    """Return ``forget``, ``review``, ``excluded`` and ``recipes``, the same bytes for one state.

    ``excluded`` holds one conversation id per line, sorted: automation verdicts
    and erasures. After them, ``#erasures-listed`` and one ``#erased <id>`` line
    per erasure tell a server which of those are permanent; an older one reads
    the ``#`` lines as ids that match nothing. ``recipes`` is an
    ``active-recipe.json`` manifest.
    """
    erased = read_erased(state)
    excluded = sorted(read_excluded_conversations(connection) | erased)
    marks = ["#erasures-listed", *(f"#erased {one}" for one in sorted(erased))]
    listing = [*excluded, *marks] if excluded else []
    priority = read_recipe_priority(state / "synthesis")
    return {
        "forget": read_complete_lines(forget_ledger_file()),
        "review": read_complete_lines(review_ledger_file()),
        "excluded": "".join(f"{line}\n" for line in listing).encode(),
        "recipes": json.dumps({"model_priority": priority}).encode(),
    }
