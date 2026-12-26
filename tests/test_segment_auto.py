"""Segment-only refreshes and plain interactive commands share one view."""

import json
import time

import pytest
from test_archive_freshness_segments import _segment_store
from test_doctor_segment_mode import _setup

from atrium.cli import main


@pytest.fixture
def segment(tmp_path, monkeypatch):
    state = tmp_path / "state"
    state.mkdir()
    monkeypatch.setenv("ATRIUM_STATE", str(state))
    monkeypatch.setenv("ROCKET_AGENTS_CONVERSATION_STATE", str(tmp_path / "capture"))
    index, archive, _ = _setup(tmp_path)
    archive.write_text("invalid v1 file\n")
    return state, ["--index", str(index)], ["--archive", str(archive)]


def test_plain_doctor_matches_published_segment_checks_without_a_switch(segment, tmp_path, capsys):
    state, command, options = segment
    _segment_store(tmp_path, time.time())
    inventory = state / "segment-inventory.json"
    inventory.write_text(json.dumps({"generationId": "a" * 64, "pendingDeliveries": 0}))
    main([*command, "doctor", *options, "--publish", "--segment-inventory", str(inventory)])
    capsys.readouterr()
    main([*command, "doctor", *options, "--json"])
    checks = json.loads(capsys.readouterr().out)["checks"]
    assert checks == json.loads((state / "status" / "doctor.json").read_text())["checks"]
    names = {check["name"] for check in checks}
    assert "archive-generation" in names
    assert names.isdisjoint({"archive-schema", "index-coverage", "synthesis", "synthesis-events"})


@pytest.mark.parametrize(
    "damage", [None, "{", "[]", "null", "{}", '{"generationId":"g","pendingDeliveries":"x"}']
)
def test_unavailable_inventory_warns_without_opening_v1(segment, tmp_path, capsys, damage):
    state, command, options = segment
    _segment_store(tmp_path, time.time())
    if damage is not None:
        (state / "segment-inventory.json").write_text(damage)
    main([*command, "doctor", *options, "--json"])
    text = capsys.readouterr().out
    assert str(tmp_path) not in text
    expected = "archive_inventory_missing" if damage is None else "archive_inventory_unreadable"
    assert any(
        item["severity"] == "warn" and item["code"] == expected
        for item in json.loads(text)["checks"]
    )


def test_a_legacy_switch_uses_segment_checks_without_an_inventory(segment, tmp_path, capsys):
    _, command, options = segment
    (tmp_path / "capture").mkdir(exist_ok=True)
    (tmp_path / "capture" / "segment-mode").touch()
    main([*command, "doctor", *options, "--json"])
    assert "archive_inventory_missing" in capsys.readouterr().out


@pytest.mark.parametrize("frozen", [False, True])
def test_refresh_reports_the_segment_store_without_frozen_file_stats(
    segment, tmp_path, capsys, frozen
):
    state, command, options = segment
    if not frozen:
        (tmp_path / "archive.jsonl").unlink()
    _segment_store(tmp_path, time.time() - 7205)
    assert main([*command, "status", *options, "--json", "--publish"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report == json.loads((state / "status" / "refresh.json").read_text())
    assert report["archive"]["exists"] and report["archive"]["ageSeconds"] >= 7205
    assert report["archive"]["bytes"] is None
    assert main([*command, "status", *options]) == 0
    assert "segment archive last written" in capsys.readouterr().out
