"""Which pages and decision files a computer sends to its server."""

import hashlib
import json

from atrium_state_fixture import atrium_state_fixture  # noqa: F401
from automation_workspace import AUTOMATION
from build_export_index import build_export_index as _build
from export_conversation import export_conversation as _conversation
from ingested_notes import ingested_notes as _notes
from long_summary import LONG
from planted_github_token import SECRET
from sent_records import sent_records as _sent
from synthesis_export_record import synthesis_export_record as _record

from atrium.erase.remember_erased import remember_erased
from atrium.forget.append_ledger import append_ledger
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.review.review_ledger_file import review_ledger_file
from atrium.store.open_store import open_store
from atrium.sync.served_pages import served_pages
from atrium.sync.source_files import source_files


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
