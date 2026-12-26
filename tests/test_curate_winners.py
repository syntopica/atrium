"""Curation reads the winners the index serves, one contribution per job."""

import json

from atrium.curate.screen_registry import screen_registry

FACT = "The storage limit for the billing account is three files."


def _write(registry, job: str, at: str, title: str, facts: list[str]) -> None:
    record = {
        "job_key": job,
        "episode_id": "e1",
        "conversation_id": "c1",
        "synthesized_at": at,
        "model_requested": "m",
        "output": {"title": title, "facts": facts},
    }
    directory = registry / "records"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{job}.json").write_text(json.dumps(record))


def test_a_stale_higher_ranked_job_yields_to_the_current_one(monkeypatch, tmp_path):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path))
    registry = tmp_path / "synthesis"
    _write(registry, "stale", "2026-11-01", "t", ["The storage limit for billing is two files."])
    _write(registry, "current", "2026-11-02", "t", [FACT])
    assert [c.text for c in screen_registry(registry).candidates] == [FACT]


def test_an_empty_higher_ranked_job_hides_nothing(monkeypatch, tmp_path):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path))
    registry = tmp_path / "synthesis"
    _write(registry, "full", "2026-11-01", "t", [FACT])
    _write(registry, "empty", "2026-11-02", "", [])
    assert [c.text for c in screen_registry(registry).candidates] == [FACT]


def test_a_fact_repeated_by_one_job_counts_once(monkeypatch, tmp_path):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path))
    registry = tmp_path / "synthesis"
    _write(registry, "a", "2026-11-01", "t", [FACT, FACT.lower()])
    report = screen_registry(registry)
    assert report.facts == 2
    assert len(report.candidates[0].sources) == 1
