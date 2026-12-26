"""An instance holding every kind of trace an erasure removes."""

import json

import numpy as np
from embed_conversation import embed_conversation as _embed
from scribe_codex_id import scribe_codex_id as _codex_id
from scribe_erased_id import CLAUDE
from scribe_export import EXPORT
from scribe_synthesis import scribe_synthesis as _synthesis

from atrium.cli import main
from atrium.synthesize.write_record import write_record


def erasable_instance(state):
    index = state / "index.sqlite3"
    main(["--index", str(index), "ingest", str(EXPORT)])
    registry = state / "synthesis"
    codex = _codex_id()
    for conversation_id in (CLAUDE, codex):
        record = _synthesis(conversation_id)
        write_record(registry, record["job_key"], record)
    backup = registry / "records.bak-20260101"
    backup.mkdir()
    erased = _synthesis(CLAUDE)
    (backup / f"{erased['job_key']}.json").write_text(json.dumps(erased), encoding="utf-8")
    (registry / "partials").mkdir()
    (registry / "partials" / "cached.json").write_text("{}", encoding="utf-8")
    (state / "dense-matrix.npz").write_bytes(b"stale")
    (state / "dense-matrix.npz.partial").write_bytes(b"partial")
    curation = state / "curation"
    curation.mkdir()
    rows = [
        {"candidate_id": "c-erased", "sources": [{"conversation_id": CLAUDE}], "text": "erased"},
        {"candidate_id": "c-kept", "sources": [{"conversation_id": codex}], "text": "kept"},
    ]
    (curation / "candidates.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )
    erased_job = _synthesis(CLAUDE)["job_key"]
    (curation / "quarantine.jsonl").write_text(
        json.dumps({"text": "erased fact", "reason": "r", "job_key": erased_job}) + "\n",
        encoding="utf-8",
    )
    run = curation / "proposals" / "20260101T000000Z"
    run.mkdir(parents=True)
    (run / "manifest.json").write_text(json.dumps({"refused": [{"candidate_id": "c-erased"}]}))
    (run / "review.md").write_text("- erased claim text\n")
    kept_run = curation / "proposals" / "20260102T000000Z"
    kept_run.mkdir()
    (kept_run / "manifest.json").write_text(json.dumps({"refused": [{"candidate_id": "c-kept"}]}))
    (curation / "pairs.jsonl").write_text(
        json.dumps({"left": "c-erased", "right": "c-kept"}) + "\n", encoding="utf-8"
    )
    (curation / "candidate-ids.jsonl").write_text('"c-erased"\n"c-kept"\n', encoding="utf-8")
    np.arange(2 * 384, dtype=np.float32).tofile(curation / "candidates.f32")
    main(["--index", str(index), "ingest-synthesis"])
    for conversation_id in (CLAUDE, f"synthesis/{CLAUDE}", codex):
        _embed(index, conversation_id)
    return index, registry, backup, codex
