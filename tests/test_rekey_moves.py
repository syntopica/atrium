"""Both re-key passes keep every claim and every decision that named the old identity."""

import json
import threading
from pathlib import Path

import pytest

from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.forget.forgotten_ids import forgotten_ids
from atrium.ingest.record_identity import record_identity
from atrium.review.review_ledger_file import review_ledger_file
from atrium.review.review_states import review_states
from atrium.synthesize.episode_identity import episode_identity
from atrium.synthesize.job_identity import job_identity
from atrium.synthesize.qualify_event_id import qualify_event_id
from atrium.synthesize.record_path import record_path
from atrium.synthesize.rekey_synthesis_record import rekey_synthesis_record
from atrium.synthesize.rekey_synthesis_registry import rekey_synthesis_registry
from atrium.synthesize.repair_mis_stamped_records import repair_mis_stamped_records
from atrium.synthesize.write_record import write_record

CONVERSATION = "c" * 64


@pytest.fixture
def registry(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path))
    return tmp_path / "synthesis"


def _legacy(stamp=None, output="paid"):
    episode = episode_identity(CONVERSATION, ["e1"])
    record = {
        "job_key": job_identity(CONVERSATION, "rev-1", episode, "m"),
        "conversation_id": CONVERSATION,
        "revision_sha256": "rev-1",
        "episode_id": episode,
        "event_ids": ["e1"],
        "model_requested": "m",
        "output": {"facts": [output]},
    }
    return record if stamp is None else {**record, "event_id_schema": stamp}


def _ids(record):
    return record_identity(f"synthesis/{CONVERSATION}", record["episode_id"])


def _archive(tmp_path):
    path = tmp_path / "archive.jsonl"
    conversation = {"id": CONVERSATION, "events": [{"id": qualify_event_id(CONVERSATION, "e1")}]}
    path.write_text("{}\n" + json.dumps(conversation) + "\n")
    return path


def _run(kind, registry, tmp_path, *, apply):
    if kind == "rekey":
        return rekey_synthesis_registry(registry, apply=apply)
    return repair_mis_stamped_records(registry, _archive(tmp_path), apply=apply)


def _seed(kind, registry, **kwargs):
    record = _legacy(None if kind == "rekey" else 2, **kwargs)
    write_record(registry, record["job_key"], record)
    return record


KINDS = ["rekey", "repair"]
COUNT = {"rekey": "moved", "repair": "repaired"}


@pytest.mark.parametrize("kind", KINDS)
def test_rekey_keeps_a_divergent_destination_and_counts_it_the_same_dry(kind, registry, tmp_path):
    old = _seed(kind, registry)
    taken = rekey_synthesis_record(_legacy(output="other"))
    write_record(registry, taken["job_key"], taken)

    for apply in (False, True, True):
        report = _run(kind, registry, tmp_path, apply=apply)
        assert (report[COUNT[kind]], report["collided"]) == (0, 1)

    assert json.loads(record_path(registry, old["job_key"]).read_text()) == old
    assert json.loads(record_path(registry, taken["job_key"]).read_text()) == taken


@pytest.mark.parametrize("kind", KINDS)
def test_rekey_of_two_sources_converging_on_one_key_keeps_both_claims(kind, registry, tmp_path):
    first = _seed(kind, registry)
    other = {**first, "output": {"facts": ["a second claim"]}}
    (registry / "records" / f"{'f' * 32}.json").write_text(json.dumps(other))

    planned = _run(kind, registry, tmp_path, apply=False)
    applied = _run(kind, registry, tmp_path, apply=True)

    assert (planned[COUNT[kind]], planned["collided"]) == (1, 1)
    assert (applied[COUNT[kind]], applied["collided"]) == (1, 1)
    stored = [json.loads(p.read_text())["output"] for p in (registry / "records").glob("*.json")]
    assert sorted(o["facts"][0] for o in stored) == ["a second claim", "paid"]


@pytest.mark.parametrize("kind", KINDS)
def test_rekey_carries_decisions_and_supersessions_to_the_new_identity(kind, registry, tmp_path):
    old = _seed(kind, registry)
    for ledger, event in ((forget_ledger_file(), "forget"), (review_ledger_file(), "accept")):
        ledger.parent.mkdir(parents=True)
        ledger.write_text(json.dumps({"record_id": _ids(old), "event": event}) + "\n")
    correction = {"job_key": "a" * 32, "conversation_id": "x", "episode_id": "y"}
    write_record(
        registry,
        "a" * 32,
        {**correction, "event_ids": [], "event_id_schema": 2, "supersedes": [_ids(old)]},
    )

    planned = _run(kind, registry, tmp_path, apply=False)
    applied = _run(kind, registry, tmp_path, apply=True)
    _run(kind, registry, tmp_path, apply=True)

    new = _ids(rekey_synthesis_record(_legacy()))
    assert (planned["carried"], planned["repointed"]) == (2, 1)
    assert (applied["carried"], applied["repointed"]) == (2, 1)
    assert new in forgotten_ids(forget_ledger_file())
    assert review_states(review_ledger_file())[new] == "accept"
    assert json.loads(record_path(registry, "a" * 32).read_text())["supersedes"] == [new]
    assert len(forget_ledger_file().read_text().splitlines()) == 2


def test_a_moving_record_keeps_its_supersession_of_another_moving_one(registry):
    old = _legacy()
    episode = episode_identity(CONVERSATION, ["e2"])
    correction = {
        **_legacy(output="corrected"),
        "event_ids": ["e2"],
        "episode_id": episode,
        "job_key": job_identity(CONVERSATION, "rev-1", episode, "m"),
        "supersedes": [_ids(old)],
    }
    for record in (old, correction):
        write_record(registry, record["job_key"], record)

    rekey_synthesis_registry(registry, apply=True)

    moved = rekey_synthesis_record(correction)["job_key"]
    stored = json.loads(record_path(registry, moved).read_text())
    assert stored["supersedes"] == [_ids(rekey_synthesis_record(old))]


@pytest.mark.parametrize("kind", KINDS)
def test_rekey_interrupted_before_the_old_file_goes_finishes_on_rerun(
    kind, registry, tmp_path, monkeypatch
):
    old = _seed(kind, registry)
    real = Path.unlink

    def crash(self, *args, **kwargs):
        if self == record_path(registry, old["job_key"]):
            raise OSError("power cut")
        real(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", crash)
    with pytest.raises(OSError, match="power cut"):
        _run(kind, registry, tmp_path, apply=True)
    monkeypatch.setattr(Path, "unlink", real)

    _run(kind, registry, tmp_path, apply=True)

    new = rekey_synthesis_record(_legacy())["job_key"]
    assert [p.stem for p in (registry / "records").glob("*.json")] == [new]


@pytest.mark.parametrize("kind", KINDS)
def test_two_concurrent_rekey_passes_move_a_record_once(kind, registry, tmp_path):
    _seed(kind, registry)
    _archive(tmp_path)
    start, reports, errors = threading.Barrier(2), [], []

    def run():
        start.wait()
        try:
            reports.append(_run(kind, registry, tmp_path, apply=True))
        except Exception as error:
            errors.append(error)

    threads = [threading.Thread(target=run) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    assert sum(report[COUNT[kind]] for report in reports) == 1
    assert len(list((registry / "records").glob("*.json"))) == 1
