"""Runs of the synthesis lane are recognised and never indexed or synthesized."""

from archived_conversation import archived_conversation as _conversation
from automation_workspace import AUTOMATION
from conversation_revision import conversation_revision as _revision
from count_conversation_records import count_conversation_records as _count
from count_vectors import count_vectors as _vectors
from load_test_sql import load_test_sql
from revision_paths import revision_paths as _state
from revision_synthesis import revision_synthesis as _synthesis
from write_conversation_archive import write_conversation_archive as _write_archive

from atrium.cli import main
from atrium.doctor.archive_admissions import ArchiveAdmissions
from atrium.doctor.index_coverage import index_coverage
from atrium.ingest.is_excluded_automation import is_excluded_automation
from atrium.store.open_store import open_store
from atrium.synthesize.population_report import population_report
from atrium.synthesize.write_record import write_record


def test_only_the_synthesis_lanes_scratch_directory_is_automation():
    assert is_excluded_automation("codex", AUTOMATION)
    assert is_excluded_automation("codex", "/private" + AUTOMATION + "/")
    assert not is_excluded_automation("claude", AUTOMATION)
    assert not is_excluded_automation("codex", "/var/folders/ab/xy12z/T/other-tool-k3j9")
    assert not is_excluded_automation("codex", AUTOMATION + "/nested")
    assert not is_excluded_automation("codex", None)


def test_each_automation_creator_is_matched_exactly():
    temp = "/var/folders/ab/xy12z/T"
    assert is_excluded_automation("codex", f"{temp}/brain-ingest-a1/01K2ZQ8F9V3M4N5P6R7S8T9W0X")
    assert is_excluded_automation("codex", f"/private{temp}/worker-task-q9/workspace")
    assert is_excluded_automation("codex", f"{temp}/clips-triage-z3Ab9Q")
    assert not is_excluded_automation("codex", f"{temp}/clips-triage-agy-z3Ab9Q")
    assert not is_excluded_automation("codex", f"{temp}/brain-ingest-a1/personal-notes")
    assert not is_excluded_automation("codex", f"{temp}/brain-ingest-a1")
    assert not is_excluded_automation("codex", f"{temp}/worker-task-q9")
    assert not is_excluded_automation("codex", f"{temp}/bench-0nslq2")
    assert is_excluded_automation("codex", f"{temp}/bench-0nslq2o6")
    assert is_excluded_automation("codex", f"{temp}/judge-udd9t_vv")
    assert not is_excluded_automation("codex", f"{temp}/bench-0nslq2o6/nested")


def test_automation_is_indexed_as_nothing_and_its_synthesis_is_dropped(tmp_path, monkeypatch):
    state, index, archive = _state(tmp_path, monkeypatch)
    _write_archive(
        archive,
        [_conversation("keep"), _conversation("auto", source="codex", workspace=AUTOMATION)],
    )
    main(["--index", str(index), "ingest", str(archive)])
    assert _count(index, "auto") == 0
    assert _revision(index, "auto")[0] == "excluded_automation"
    for conversation_id in ("keep", "auto"):
        record = _synthesis(conversation_id)
        write_record(state / "synthesis", record["job_key"], record)
    assert main(["ingest-synthesis"]) == 0
    assert _count(index, "synthesis/keep") == 1
    assert _count(index, "synthesis/auto") == 0
    rows = population_report(state / "synthesis", {"keep-ep-1"}, {"auto"})
    assert [(row["intended"], row["indexed"], row["excluded"]) for row in rows] == [(1, 1, 1)]


def test_the_next_ingest_cleans_an_index_built_before_the_rule(tmp_path, monkeypatch):
    """Rows, synthesis and vectors of automation indexed before the exclusion all go."""
    state, index, archive = _state(tmp_path, monkeypatch)
    _write_archive(
        archive,
        [
            _conversation("keep"),
            _conversation("auto", source="codex", workspace="/private" + AUTOMATION),
        ],
    )
    monkeypatch.setattr(
        "atrium.commands.run_ingest.is_excluded_automation", lambda provider, workspace: False
    )
    main(["--index", str(index), "ingest", str(archive)])
    for conversation_id in ("keep", "auto"):
        record = _synthesis(conversation_id)
        write_record(state / "synthesis", record["job_key"], record)
    main(["ingest-synthesis"])
    assert _count(index, "auto") == 1
    assert _count(index, "synthesis/auto") == 1
    connection = open_store(index)
    with connection:
        for conversation_id in ("auto", "synthesis/auto"):
            for (record_id,) in connection.execute(
                load_test_sql("revisions/select_record_ids"), (conversation_id,)
            ).fetchall():
                connection.execute(load_test_sql("insert_vector"), (record_id, b"\0" * 8))
    connection.close()
    monkeypatch.undo()
    monkeypatch.setenv("ATRIUM_STATE", str(state))
    main(["--index", str(index), "ingest", str(archive)])
    main(["ingest-synthesis"])
    assert _count(index, "auto") == 0
    assert _count(index, "synthesis/auto") == 0
    assert _vectors(index) == 0
    assert _count(index, "keep") == 1
    assert _count(index, "synthesis/keep") == 1


def test_doctor_does_not_count_excluded_automation_as_missing(tmp_path, monkeypatch):
    _state_dir, index, archive = _state(tmp_path, monkeypatch)
    _write_archive(
        archive,
        [_conversation("keep"), _conversation("auto", source="codex", workspace=AUTOMATION)],
    )
    main(["--index", str(index), "ingest", str(archive)])
    connection = open_store(index, read_only=True)
    try:
        finding = index_coverage(
            connection,
            ArchiveAdmissions(all_ids={"keep", "auto"}, admitting_ids={"keep", "auto"}),
        )
    finally:
        connection.close()
    assert finding.severity == "ok"
    assert finding.detail["missing"] == 0
    assert finding.detail["excluded_automation"] == 1
