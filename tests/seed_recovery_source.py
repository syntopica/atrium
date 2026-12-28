"""Populate the drill's source with decisions that a fresh index cannot infer."""

import json

from authority_corpus import conversation, ingest, ledger, write_archive
from server_memory import PROJECT, exported

from atrium.erase.erased_conversations_file import erased_conversations_file
from atrium.ingest.record_identity import record_identity
from atrium.remember.remember import remember


def seed_recovery_source(computer):
    state = computer.state
    (state / "synthesis").mkdir(parents=True)
    (state / "sync").mkdir()
    (state / "sync/held-back.txt").write_text("brain/private.md\n")
    (state / "workspace-aliases.json").write_text(json.dumps({"[HOME]/p/old": PROJECT}))
    (state / "synthesis/active-recipe.json").write_text('{"model_priority":["chosen"]}')
    erased_conversations_file(state).write_text("retired\n")
    ledger("forget", record_identity("synthesis/hidden", "hidden-ep-1"))
    archive = computer.root / "archive.jsonl"
    message = {**conversation("seed"), "workspace": "[HOME]/p/old"}
    write_archive(archive, [message], generationId="generation-one")
    assert ingest(computer.index, archive) == 0
    computer.records(
        exported("seed", model="chosen", summary="The storeroom lock is blue."),
        exported("seed", summary="The alternate recipe lost."),
        exported("hidden"),
    )
    computer.pages(guide="# Guide\n\nUse the side door.", private="# Private\n\nThe spare room.")
    receipt = remember(
        {"title": "Lock update", "summary": "The lock is now green."},
        PROJECT,
        supersedes=[record_identity("synthesis/seed", "seed-ep-1")],
        registry=state / "synthesis",
        index=computer.index,
        embedder=None,
    )
    assert receipt["searchable_now"]
