"""The four small files from which a server applies this computer's decisions."""

import json
import sqlite3
from pathlib import Path

from atrium.erase.read_erased import read_erased
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.review.review_ledger_file import review_ledger_file
from atrium.sql.load_sql import load_sql
from atrium.sync.read_complete_lines import read_complete_lines
from atrium.synthesize.read_recipe_priority import read_recipe_priority


def source_files(connection: sqlite3.Connection, state: Path) -> dict[str, bytes]:
    """Return ``forget``, ``review``, ``excluded`` and ``recipes``, the same bytes for one state.

    ``excluded`` holds one conversation id per line, sorted: automation verdicts
    and erasures. ``recipes`` is an ``active-recipe.json`` manifest.
    """
    automation = connection.execute(load_sql("sync/excluded_conversations"))
    excluded = sorted({row[0] for row in automation} | read_erased(state))
    priority = read_recipe_priority(state / "synthesis")
    return {
        "forget": read_complete_lines(forget_ledger_file()),
        "review": read_complete_lines(review_ledger_file()),
        "excluded": "".join(f"{conversation_id}\n" for conversation_id in excluded).encode(),
        "recipes": json.dumps({"model_priority": priority}).encode(),
    }
