"""Only an export that proves what it holds may remove what the index holds."""

import sqlite3

import pytest
from authority_corpus import LONG, conversation, dump, ingest, ledger, write_archive

from atrium.cli import main


@pytest.fixture
def paths(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    return tmp_path / "state" / "index.sqlite3", tmp_path / "archive.jsonl"


def _held(index):
    return sorted({(row[2], row[4]) for row in dump(index)["records"]})


@pytest.mark.parametrize("options", [(), ("--partial",)])
def test_a_conversation_delivered_twice_changes_nothing(paths, capsys, options):
    index, archive = paths
    write_archive(archive, [conversation("c"), conversation("d")])
    assert ingest(index, archive) == 0
    write_archive(archive, [conversation("c"), conversation("c")])
    assert ingest(index, archive, *options) == 2
    assert _held(index) == [("c", "pi"), ("d", "pi")]
    assert "twice" in capsys.readouterr().err


@pytest.mark.parametrize("records", [True, "1", -1, 1.0, 2])
@pytest.mark.parametrize("options", [(), ("--partial",)])
def test_a_wrong_or_mistyped_count_is_refused(paths, records, options):
    index, archive = paths
    write_archive(archive, [conversation("c"), conversation("d")])
    assert ingest(index, archive) == 0
    write_archive(archive, [conversation("c", LONG + " edited")], records=records)
    before = dump(index)
    assert ingest(index, archive, *options) == 2
    assert dump(index) == before


@pytest.mark.parametrize("manifest", [{"records": None}, {"complete": False}])
def test_an_export_that_cannot_prove_completeness_removes_nothing(paths, capsys, manifest):
    index, archive = paths
    write_archive(archive, [conversation("c"), conversation("d")])
    assert ingest(index, archive) == 0
    write_archive(archive, [conversation("c", LONG + " edited")], **manifest)
    assert ingest(index, archive) == 0
    assert _held(index) == [("c", "pi"), ("d", "pi")]
    assert "nothing absent was removed" in capsys.readouterr().err


def test_an_export_that_cannot_prove_completeness_applies_no_policy(paths):
    index, archive = paths
    write_archive(archive, [conversation("c"), conversation("d")], generationId="g1")
    assert ingest(index, archive) == 0
    ledger("forget", "any-record")
    write_archive(archive, [conversation("c")], generationId="g1", complete=False)
    assert ingest(index, archive) == 0
    # "d" was not rebuilt under the new policy, so a slice still has to wait.
    write_archive(archive, [conversation("c", LONG + " edited")], generationId="g1")
    assert ingest(index, archive, "--partial") == 5


def test_a_named_export_must_declare_its_count(paths):
    index, archive = paths
    write_archive(archive, [conversation("c")], generationId="g1", records=None)
    assert ingest(index, archive) == 2


@pytest.mark.parametrize(
    "item", [conversation("synthesis/c"), conversation("c", source="synthesis")]
)
def test_the_synthesis_namespace_is_refused(paths, item):
    index, archive = paths
    write_archive(archive, [item])
    assert ingest(index, archive) == 2


@pytest.mark.parametrize("options", [(), ("--partial",)])
def test_another_provider_cannot_take_a_conversation_id(paths, capsys, options):
    index, archive = paths
    write_archive(archive, [conversation("c"), conversation("d")])
    assert ingest(index, archive) == 0
    write_archive(archive, [conversation("c", LONG + " other", source="codex")])
    assert ingest(index, archive, *options) == 2
    assert _held(index) == [("c", "pi"), ("d", "pi")]
    assert "already holds" in capsys.readouterr().err


def test_clearing_a_named_baseline_is_announced(paths, capsys):
    index, archive = paths
    write_archive(archive, [conversation("c")], generationId="g1")
    assert ingest(index, archive) == 0
    write_archive(archive, [conversation("c")])
    assert ingest(index, archive) == 0
    assert dump(index)["generation"] == []
    assert "cleared the baseline g1" in capsys.readouterr().err


def test_a_full_ingest_holds_the_writer_before_its_first_decision(paths, monkeypatch):
    index, archive = paths
    write_archive(archive, [conversation("c")])
    assert ingest(index, archive) == 0
    seen = []
    module = __import__("atrium.commands.run_ingest", fromlist=["read_revisions"])
    read = module.read_revisions

    def probe(connection, provider):
        other = sqlite3.connect(index, timeout=0)
        try:
            other.execute("BEGIN IMMEDIATE")
            seen.append("free")
        except sqlite3.OperationalError:
            seen.append("held")
        finally:
            other.close()
        return read(connection, provider)

    monkeypatch.setattr(module, "read_revisions", probe)
    assert ingest(index, archive) == 0
    assert seen == ["held"]


def test_two_note_roots_with_one_relative_path_are_refused(paths, tmp_path, capsys):
    index, _archive = paths
    for name in ("one", "two"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "same.md").write_text(f"# {name}\n\n{LONG}\n", encoding="utf-8")
    command = ["--index", str(index), "ingest-notes", "--provider"]
    assert main([*command, "one", str(tmp_path / "one")]) == 0
    before = dump(index)
    assert main([*command, "two", str(tmp_path / "two")]) == 2
    assert dump(index) == before
    assert "already holds" in capsys.readouterr().err
