"""One failed model call must not discard the other answers."""

import json
from unittest.mock import Mock

import pytest

from atrium.curate import run_curate_cluster_cli as cluster
from atrium.curate import run_curate_propose_cli as propose
from atrium.curate import run_curate_publishable_cli as publishable
from atrium.curate.jsonl_rows import jsonl_rows
from atrium.store.open_store import open_store


@pytest.fixture
def directory(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path))
    result = tmp_path / "curation"
    result.mkdir()
    claims = [
        {
            "text": f"Project {name} has a retention policy of thirty days.",
            "candidate_id": name,
            "project": "demo",
            "durability": "durable",
            "episodes": 1,
            "first_seen": "2026-01-01",
            "last_seen": "2026-02-01",
        }
        for name in "abc"
    ]
    (result / "claims.jsonl").write_text("".join(json.dumps(row) + "\n" for row in claims))
    return result


def test_publishability_keeps_verdicts_either_side_of_a_failure(directory, monkeypatch, capsys):
    answer = ("durable_knowledge", {"asserted": "policy"})
    lane = Mock(side_effect=[answer, RuntimeError("unavailable"), answer])
    monkeypatch.setattr(publishable, "claim_publishability", lane)
    assert publishable.run_curate_publishable_cli(3) == 1
    assert "1 failed" in capsys.readouterr().out
    rows = jsonl_rows(directory / "publishability.jsonl")
    assert [row["candidate_id"] for row in rows] == ["a", "c"]


def test_clustering_keeps_judged_pairs_either_side_of_a_failure(directory, monkeypatch, capsys):
    monkeypatch.setattr(cluster, "Embedder", object)
    pairs = [(0, 1, 0.95), (0, 2, 0.93), (1, 2, 0.91)]
    monkeypatch.setattr(cluster, "claim_pairs", Mock(return_value=pairs))
    answer = ("equivalent", {})
    monkeypatch.setattr(cluster, "pair_relation", Mock(side_effect=[answer, ValueError(), answer]))
    assert cluster.run_curate_cluster_cli(0.9, 3, 3) == 1
    assert "1 failed" in capsys.readouterr().out
    rows = jsonl_rows(directory / "relations.jsonl")
    assert [(row["left"], row["right"]) for row in rows] == [("a", "b"), ("b", "c")]
    assert jsonl_rows(directory / "clusters.jsonl")[0]["members"] == ["a", "b"]


def test_proposals_keep_placements_either_side_of_a_failure(directory, monkeypatch, capsys):
    open_store(directory.parent / "index.sqlite3").close()
    monkeypatch.setattr(propose, "instance_directory", lambda: directory.parent)
    monkeypatch.setattr(propose, "Embedder", object)
    monkeypatch.setattr(propose, "load_page_library", Mock(return_value=object()))
    (directory / "publishability.jsonl").write_text(
        "".join(
            json.dumps({"candidate_id": name, "verdict": "durable_knowledge"}) + "\n"
            for name in "abc"
        )
    )
    page = "brain/projects/demo.md"
    answer = (page, "project policy", [page])
    monkeypatch.setattr(
        propose, "claim_destination", Mock(side_effect=[answer, KeyError(), answer])
    )
    assert propose.run_curate_propose_cli(3) == 1
    assert "1 failed" in capsys.readouterr().out
    manifest = json.loads(next(directory.rglob("manifest.json")).read_text())
    assert [row["candidate_id"] for row in manifest["placed"][page]] == ["a", "c"]
    assert manifest["failed"] == ["b"]
    assert manifest["refused"] == []
