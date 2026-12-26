"""The id of the export's Codex conversation."""

import json

from scribe_export import EXPORT


def scribe_codex_id():
    lines = EXPORT.read_text(encoding="utf-8").splitlines()[1:]
    return next(json.loads(line)["id"] for line in lines if json.loads(line)["source"] == "codex")
