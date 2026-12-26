"""What a computer sends to its server: only what its own index serves, redacted."""

import json
from dataclasses import replace

import pytest
from atrium_state_fixture import atrium_state_fixture  # noqa: F401
from automation_workspace import AUTOMATION
from build_export_index import build_export_index as _build
from export_conversation import export_conversation as _conversation
from planted_github_token import SECRET
from sent_records import sent_records as _sent
from server_memory import PROJECT as WORKSPACE
from synthesis_export_record import synthesis_export_record as _record

from atrium.commands.run_ingest import run_ingest
from atrium.forget.append_ledger import append_ledger
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.ingest.record_identity import record_identity
from atrium.ingest.to_synthesis_records import to_synthesis_records
from atrium.sync.exported_record import ExportedRecord
from atrium.sync.record_digest import record_digest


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
