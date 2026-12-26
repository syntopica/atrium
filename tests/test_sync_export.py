"""What a computer sends to its server: only what its own index serves, redacted."""

import hashlib
import json
from dataclasses import replace

import pytest

from atrium.commands.run_ingest import run_ingest
from atrium.commands.run_ingest_notes import run_ingest_notes
from atrium.commands.run_ingest_synthesis import run_ingest_synthesis
from atrium.erase.remember_erased import remember_erased
from atrium.forget.append_ledger import append_ledger
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.ingest.record_identity import record_identity
from atrium.ingest.to_synthesis_records import to_synthesis_records
from atrium.review.review_ledger_file import review_ledger_file
from atrium.store.open_store import open_store
from atrium.sync.exported_record import ExportedRecord
from atrium.sync.record_digest import record_digest
from atrium.sync.served_pages import served_pages
from atrium.sync.served_records import served_records
from atrium.sync.source_files import source_files
from atrium.synthesize.write_record import write_record

SECRET = "ghp_" + "A1b2C3d4E5" * 3
AUTOMATION = "/var/folders/ab/xy12z/T/atrium-codex-k3j9"
LONG = "a durable decision, long enough to be kept as a record of its own"
WORKSPACE = "[HOME]/p/demo"


def _key(name):
    return hashlib.sha256(name.encode()).hexdigest()[:32]


def _record(conversation_id, episode="ep-1", model="codex-cli-default", **output):
    return {
        "job_key": _key(f"{conversation_id}-{episode}-{model}"),
        "conversation_id": conversation_id,
        "episode_id": f"{conversation_id}-{episode}",
        "model_requested": model,
        "authored_at": "2026-10-01T00:00:00Z",
        "output": {"title": "Title", "summary": LONG, "facts": [], "open_ends": [], **output},
    }


def _conversation(conversation_id, source="pi", workspace=WORKSPACE):
    return {
        "id": conversation_id,
        "source": source,
        "workspace": workspace,
        "startedAt": "2026-10-01T00:00:00Z",
        "provenance": {"contentSha256": f"sha-{conversation_id}"},
        "events": [{"id": "e1", "kind": "message", "role": "assistant", "text": LONG}],
    }


@pytest.fixture
def state(tmp_path, monkeypatch):
    directory = tmp_path / "state"
    monkeypatch.setenv("ATRIUM_STATE", str(directory))
    return directory


def _build(state, tmp_path, records, conversations=()):
    """Write the registry records and index them with the real ingests."""
    for record in records:
        write_record(state / "synthesis", record["job_key"], record)
    index = state / "index.sqlite3"
    if conversations:
        archive = tmp_path / "archive.jsonl"
        lines = [
            json.dumps({"kind": "rocket-agents-conversation-export", "records": len(conversations)})
        ]
        lines += [json.dumps(c) for c in conversations]
        archive.write_text("\n".join(lines) + "\n", encoding="utf-8")
        run_ingest(index, archive)
    run_ingest_synthesis(index)
    return index


def _sent(index, state, held_back=frozenset()):
    connection = open_store(index)
    try:
        return list(served_records(connection, state / "synthesis", held_back))
    finally:
        connection.close()


def test_each_record_carries_the_project_of_the_index(state, tmp_path):
    record = _record("conv")
    index = _build(state, tmp_path, [record], [_conversation("conv")])

    (exported,) = _sent(index, state)

    assert (exported.job_key, exported.project) == (record["job_key"], WORKSPACE)
    assert exported.record == record


def test_automation_and_forgotten_episodes_are_not_sent(state, tmp_path):
    records = [_record("keep"), _record("robot"), _record("gone"), _record("later")]
    append_ledger(
        forget_ledger_file(),
        [{"record_id": record_identity("synthesis/gone", "gone-ep-1"), "event": "forget"}],
    )
    index = _build(
        state, tmp_path, records, [_conversation("robot", source="codex", workspace=AUTOMATION)]
    )
    # Forgotten after the last ingest: the index still holds it.
    append_ledger(
        forget_ledger_file(),
        [{"record_id": record_identity("synthesis/later", "later-ep-1"), "event": "forget"}],
    )

    assert [e.job_key for e in _sent(index, state)] == [records[0]["job_key"]]


def test_a_verdict_written_after_the_synthesis_ingest_holds_the_episode(state, tmp_path):
    index = _build(state, tmp_path, [_record("robot")])
    archive = tmp_path / "archive.jsonl"
    archive.write_text(
        json.dumps(_conversation("robot", source="codex", workspace=AUTOMATION)) + "\n"
    )
    run_ingest(index, archive)

    assert _sent(index, state) == []


def test_only_the_served_recipe_of_an_episode_is_sent(state, tmp_path):
    served = _record("conv")
    other = _record("conv", model="claude-sonnet-5")
    index = _build(state, tmp_path, [served, other])

    assert [e.job_key for e in _sent(index, state)] == [served["job_key"]]


def test_a_raw_registry_record_is_redacted_before_it_leaves(state, tmp_path):
    record = _record("conv", summary=f"token {SECRET}", facts=[f"also {SECRET}"])
    record["output"]["extra"] = {"nested": [[SECRET]]}
    index = _build(state, tmp_path, [record])

    (exported,) = _sent(index, state)

    assert SECRET not in json.dumps(exported.record)
    assert "[REDACTED:" in exported.record["output"]["facts"][0]
    assert "extra" not in exported.record["output"]


TOKEN = "Zq7" * 8
PEM = "MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQ"
# Assembled, so the secret scanner does not read the test as a key.
BEGIN, END = (f"-----{edge} PRIVATE KEY-----" for edge in ("BEGIN", "END"))
SPLIT_SECRETS = {
    "label": ["Client secret:", f"`{TOKEN}`"],
    "assignment": ["password =", TOKEN],
    "bearer": ["Authorization: Bearer", TOKEN],
    "table": ["| Service | Password |", "|---|---|", f"| db | {TOKEN} |"],
    "table header apart": ["| Service | Password |\n|---|---|", f"| db | {TOKEN} |"],
    "pem": [BEGIN, PEM, PEM, END],
}


@pytest.mark.parametrize("facts", SPLIT_SECRETS.values(), ids=SPLIT_SECRETS)
def test_a_secret_split_across_parts_does_not_leave_and_rows_stay_equal(state, tmp_path, facts):
    record = _record("conv", facts=facts)
    record["output"]["extra"] = facts
    index = _build(state, tmp_path, [record])

    (exported,) = _sent(index, state)

    sent = json.dumps(exported.record)
    assert TOKEN not in sent and PEM not in sent
    assert list(to_synthesis_records(exported.record, None)) == list(
        to_synthesis_records(record, None)
    )


def test_an_episode_with_nothing_split_keeps_its_structure(state, tmp_path):
    record = _record("conv", facts=[f"token {SECRET}", "second"], open_ends=["third"])
    index = _build(state, tmp_path, [record])

    (exported,) = _sent(index, state)

    assert exported.record["output"]["facts"][1] == "second"
    assert exported.record["output"]["open_ends"] == ["third"]
    assert list(to_synthesis_records(exported.record, None)) == list(
        to_synthesis_records(record, None)
    )


def test_only_the_parts_the_index_reads_are_sent(state, tmp_path):
    record = _record("conv", facts=["first"], open_ends=["third"])
    record["output"]["title_note"] = "a harmless remark"
    del record["output"]["summary"]
    index = _build(state, tmp_path, [record])

    (exported,) = _sent(index, state)

    assert exported.record["output"] == {
        "title": "Title",
        "facts": ["first"],
        "open_ends": ["third"],
    }


def test_a_secret_split_inside_a_stray_key_does_not_leave(state, tmp_path):
    record = _record("conv")
    record["output"]["__unparsedToolInput"] = ["Client secret:", f"`{TOKEN}`"]
    index = _build(state, tmp_path, [record])

    (exported,) = _sent(index, state)

    assert TOKEN not in json.dumps(exported.record)
    assert "__unparsedToolInput" not in exported.record["output"]
    assert list(to_synthesis_records(exported.record, WORKSPACE)) == list(
        to_synthesis_records(record, WORKSPACE)
    )


@pytest.mark.parametrize(
    "output",
    [
        # Joined, the title is redacted differently, so no collapsed form keeps it.
        {"title": f"`{BEGIN}`", "summary": PEM},
        # Joined, the row is a table header: only the part alone redacts it.
        {"facts": [f"| password | {TOKEN} |", "|---|---|"]},
        {"facts": 7},
        # Collapsed, the summary alone is redacted further than inside the text.
        {"title": f"{BEGIN}s", "summary": f"{PEM[:40]}{BEGIN}x", "facts": [END]},
        # Collapsed, joining title and summary again is redacted further.
        {"title": "Bearer", "summary": "user:pw@example.com"},
    ],
    ids=["title", "kept by the local index", "not text", "a part changes", "the join changes"],
)
def test_an_episode_that_cannot_be_sent_safely_stays(state, tmp_path, output):
    record, other = _record("conv"), _record("other")
    index = _build(state, tmp_path, [record, other])
    record["output"].update(output)
    path = state / "synthesis" / "records" / f"{record['job_key']}.json"
    path.write_text(json.dumps(record), encoding="utf-8")

    assert [e.job_key for e in _sent(index, state)] == [other["job_key"]]


def test_a_missing_or_damaged_record_does_not_stop_the_others(state, tmp_path):
    records = [_record("a"), _record("b"), _record("c"), _record("d")]
    index = _build(state, tmp_path, records)
    directory = state / "synthesis" / "records"
    (directory / f"{records[0]['job_key']}.json").unlink()
    (directory / f"{records[1]['job_key']}.json").write_text("{cut")
    (directory / f"{records[2]['job_key']}.json").write_text('{"output": "not a mapping"}')

    assert [e.job_key for e in _sent(index, state)] == [records[3]["job_key"]]


def test_the_digest_is_the_same_for_what_the_server_stores():
    record = _record("conv")
    stored = {**record, "workspace": WORKSPACE, "received_from": "key-1"}
    local = ExportedRecord(record["job_key"], record, WORKSPACE)

    assert record_digest(local) == record_digest(ExportedRecord("k", stored, WORKSPACE))
    assert record_digest(local) != record_digest(replace(local, project="[HOME]/p/other"))
    assert record_digest(local) != record_digest(replace(local, record=_record("changed")))


def _notes(state, tmp_path, pages):
    root = tmp_path / "notes"
    for path, text in pages.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    index = state / "index.sqlite3"
    run_ingest_notes(index, root, "brain", ())
    return index, root


def _pages(index, root, held_back=frozenset()):
    connection = open_store(index)
    try:
        return list(served_pages(connection, {"brain": root}, held_back))
    finally:
        connection.close()


def test_a_page_is_redacted_and_carries_the_hash_of_what_is_sent(state, tmp_path):
    text = f"# Deploy\n\n{LONG} {SECRET}\n\n## Second\n\n{LONG}\n"
    index, root = _notes(state, tmp_path, {"a/deploy.md": text})

    (page,) = _pages(index, root)

    assert (page.provider, page.role, page.path) == ("brain", "note", "a/deploy.md")
    assert page.sha256 == hashlib.sha256(page.text.encode()).hexdigest()
    assert SECRET not in page.text and "[REDACTED:" in page.text


def test_a_page_changed_since_the_last_ingest_waits_for_the_next_one(state, tmp_path):
    index, root = _notes(state, tmp_path, {"a.md": LONG, "b.md": LONG, "c.md": LONG})
    (root / "a.md").write_text("edited", encoding="utf-8")
    (root / "b.md").unlink()

    assert [page.path for page in _pages(index, root)] == ["c.md"]


def test_a_page_that_now_points_outside_its_folder_is_not_sent(state, tmp_path):
    index, root = _notes(state, tmp_path, {"a.md": LONG, "b.md": LONG})
    outside = tmp_path / "outside.md"
    outside.write_text(LONG, encoding="utf-8")
    (root / "a.md").unlink()
    (root / "a.md").symlink_to(outside)

    assert [page.path for page in _pages(index, root)] == ["b.md"]


def test_a_provider_without_a_folder_is_not_sent(state, tmp_path):
    index, _root = _notes(state, tmp_path, {"a.md": LONG})
    connection = open_store(index)
    try:
        assert list(served_pages(connection, {}, frozenset())) == []
    finally:
        connection.close()


def test_held_back_ids_are_not_sent(state, tmp_path):
    records = [_record("a"), _record("b")]
    _build(state, tmp_path, records)
    index, root = _notes(state, tmp_path, {"a.md": LONG, "b.md": LONG})
    held = frozenset({records[0]["job_key"], "brain/a.md"})

    assert [e.job_key for e in _sent(index, state, held)] == [records[1]["job_key"]]
    assert [page.path for page in _pages(index, root, held)] == ["b.md"]


def _files(index, state):
    connection = open_store(index)
    try:
        return source_files(connection, state)
    finally:
        connection.close()


def test_excluded_lists_automation_and_erased_conversations(state, tmp_path):
    index = _build(
        state,
        tmp_path,
        [],
        [_conversation("robot", source="codex", workspace=AUTOMATION), _conversation("keep")],
    )
    remember_erased(state, ["zeta", "alpha", "robot"])

    assert _files(index, state)["excluded"] == (
        b"alpha\nrobot\nzeta\n#erasures-listed\n#erased alpha\n#erased robot\n#erased zeta\n"
    )


def test_source_files_are_the_ledgers_and_the_recipe_order(state, tmp_path):
    index = _build(state, tmp_path, [])
    manifest = state / "synthesis" / "active-recipe.json"
    manifest.write_text('{"model_priority": ["b", "a"]}', encoding="utf-8")

    empty = _files(index, state)
    append_ledger(forget_ledger_file(), [{"record_id": "r", "event": "forget"}])
    with forget_ledger_file().open("ab") as handle:
        handle.write(b'{"cut')
    review_ledger_file().parent.mkdir(parents=True)
    review_ledger_file().write_bytes(b'{"record_id": "r"}\n')
    files = _files(index, state)

    assert (empty["forget"], empty["review"], empty["excluded"]) == (b"", b"", b"")
    assert files["forget"] == b'{"event": "forget", "record_id": "r"}\n'
    assert files["review"] == b'{"record_id": "r"}\n'
    assert json.loads(files["recipes"]) == {"model_priority": ["b", "a"]}
    assert files == _files(index, state)
    assert review_ledger_file() == state / "review" / "ledger.jsonl"
