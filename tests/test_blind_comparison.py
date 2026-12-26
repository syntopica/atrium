"""Fresh inputs, independent passage judgments and shared-source scoring."""

import hashlib
import json
import subprocess
import sys

import numpy as np
import pytest

from atrium.record import Record
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation
from atrium.store.write_vectors import write_vectors
from benchmarks.memory_compare.blind_pool import blind_pool
from benchmarks.memory_compare.freeze_independent import freeze_independent
from benchmarks.memory_compare.prepare_snapshot import prepare_snapshot
from benchmarks.memory_compare.run_queries import run_queries
from benchmarks.memory_compare.score_blind import score_blind


def _questions(root, texts):
    source = root / "input.json"
    source.write_text(json.dumps({"independent": True, "questions": texts}))
    for split in ("acceptance-2026-10-11", "holdout-2026-10-15"):
        folder = root / split
        folder.mkdir(exist_ok=True)
        (folder / "labeled.jsonl").write_text(json.dumps({"question": "Previously used"}))
    return source


@pytest.mark.parametrize(
    "texts",
    [
        [],
        ["repeated", "REPEATED"],
        [" Previously   used "],
        ["password: synthetic-secret"],
        [{"question": "prejudged", "answer_conversation_id": "id"}],
    ],
)
def test_freeze_refuses_reuse_labels_and_credentials(tmp_path, texts):
    with pytest.raises(ValueError):
        freeze_independent(_questions(tmp_path, texts), tmp_path, tmp_path / "run")
    assert not (tmp_path / "run/questions.json").exists()


def _manifest(directory, manifest):
    names = ("questions.json", "queries.npy", "results.jsonl", "question_hashes.json")
    manifest["hashes"] = {
        name: hashlib.sha256((directory / name).read_bytes()).hexdigest() for name in names
    }
    (directory / "manifest.json").write_text(json.dumps(manifest))


@pytest.fixture
def run(tmp_path, monkeypatch):
    directory = tmp_path / "run"
    index = tmp_path / "index.sqlite3"
    connection = open_store(index)
    rows = [
        ("hidden-one", "synthesis/source-one", "A related discussion."),
        ("hidden-two", "synthesis/source-one", "Seven days."),
        ("hidden-three", "synthesis/source-two", "A distracting fact."),
        ("hidden-four", "synthesis/source-three", "Beyond the common retrieval budget."),
    ]
    grouped = {}
    for key, source, text in rows:
        record = Record(key, key, source, "rev", "fixture", "synthesis", text, None, None, None, 0)
        grouped.setdefault(source, []).append(record)
    with connection:
        for source, records in grouped.items():
            write_conversation(connection, source, records)
        vectors = np.zeros((len(rows), 384), dtype=np.float32)
        vectors[:, 0] = 1
        write_vectors(connection, [(key, text) for key, _, text in rows], vectors)
    connection.close()
    manifest = prepare_snapshot(index, directory)
    manifest.update(
        mem0_records=len(rows), chroma_records=len(rows), protocol={"k": 8, "judging": "blind"}
    )
    questions = freeze_independent(
        _questions(tmp_path, ["What is the duration?"]), tmp_path, directory
    )
    np.save(directory / "queries.npy", vectors[:1])
    records = [json.loads(line) for line in (directory / "corpus.jsonl").read_text().splitlines()]

    def fake(name, *args):
        if name == "mem0":
            return ["hidden-three", "hidden-two"], []
        if name == "chroma":
            raise RuntimeError("no response")
        return ["hidden-one"] * 8 + ["hidden-four"], []

    monkeypatch.setattr("benchmarks.memory_compare.run_queries.query_backend", fake)
    run_queries(questions, records, vectors[:1], {}, directory / "results.jsonl")
    _manifest(directory, manifest)
    return directory


def _judge(directory):
    packet = json.loads((directory / "review.json").read_text())
    for item in packet:
        for source in item["sources"]:
            for passage in source:
                passage["answer_bearing"] = passage["text"] == "Seven days."
    marked = directory / "marked.json"
    marked.write_text(json.dumps(packet))
    return marked


def test_blinded_pool_and_scoring_through_the_offline_cli(run):
    cmd = [sys.executable, "-m", "benchmarks.memory_compare.blind"]
    subprocess.run([*cmd, "pool", str(run)], check=True, timeout=30)
    text = (run / "review.json").read_text()
    for hidden in ("hidden-", "source-", "mem0", "atrium", "chroma", "rank", "Beyond"):
        assert hidden not in text
    assert sorted(map(len, json.loads(text)[0]["sources"])) == [1, 2]
    assert not (run / "blind_summary.json").exists()
    marked = _judge(run)
    subprocess.run([*cmd, "score", str(run), str(marked)], check=True, timeout=30)
    subprocess.run([*cmd, "verify", str(run), str(marked)], check=True, timeout=30)
    report = json.loads((run / "blind_summary.json").read_text())
    (run / "blind_summary.json").write_text("{}")
    with pytest.raises(ValueError, match="metrics differ"):
        score_blind(run, marked, verify=True)
    assert report["passage"]["mem0"]["blind/all"]["mrr_at_8"] == 0.5
    assert report["passage"]["atrium_reranked"]["blind/all"]["hits"] == 0
    assert report["source"]["atrium_reranked"]["blind/all"]["hits"] == 1
    assert report["passage"]["chroma"]["blind/all"]["errors"] == 1
    assert report["paired_passage"]["blind/atrium_reranked-minus-mem0"]["losses"] == 1


def test_missing_or_changed_judgments_do_not_earn_credit(run):
    assert blind_pool(run) == 3
    with pytest.raises(ValueError, match="binary"):
        score_blind(run, run / "review.json")
    marked = _judge(run)
    marked.write_text(marked.read_text().replace("Seven days.", "replacement"))
    with pytest.raises(ValueError, match="changed"):
        score_blind(run, marked)
    assert not (run / "blind_summary.json").exists()


def test_refuse_modified_run_and_missing_backend(run):
    journal = run / "results.jsonl"
    journal.write_text("\n".join(journal.read_text().splitlines()[1:]))
    with pytest.raises(ValueError, match="changed"):
        blind_pool(run)
    _manifest(run, json.loads((run / "manifest.json").read_text()))
    with pytest.raises(ValueError, match="missing backend"):
        blind_pool(run)


def test_execute_freezes_independent_inputs_without_premature_ranking(tmp_path, monkeypatch):
    from types import ModuleType

    directory = tmp_path / "output"
    source = _questions(tmp_path, ["An independently prepared question?"])
    index = tmp_path / "index.sqlite3"
    connection = open_store(index)
    record = Record("r", "e", "c", "rev", "fixture", "note", "Sample text.", None, None, None, 0)
    with connection:
        write_conversation(connection, "c", [record])
        write_vectors(connection, [("r", "Sample text.")], np.eye(1, 384, dtype=np.float32))
    connection.close()

    def frozen(questions, folder):
        assert json.loads((folder / "questions.json").read_text()) == questions
        np.save(folder / "queries.npy", np.eye(1, 384, dtype=np.float32))
        return {"query_vectors": 1}

    def ingest(*args):
        return object(), object(), {"mem0_records": 1, "chroma_records": 1}

    # The optional clients are installed only in the separate benchmark environment.
    clients = ModuleType("benchmarks.memory_compare.ingest_backends")
    monkeypatch.setattr(clients, "ingest_backends", ingest, raising=False)
    monkeypatch.setitem(sys.modules, clients.__name__, clients)
    module = "benchmarks.memory_compare.execute"
    monkeypatch.delitem(sys.modules, module, raising=False)
    from benchmarks.memory_compare.execute import execute

    runner = sys.modules[module]
    monkeypatch.setattr(runner, "freeze_queries", frozen)
    monkeypatch.setattr(runner, "CrossEncoder", object)
    monkeypatch.setattr(runner.importlib.metadata, "version", lambda name: "fixture")
    monkeypatch.setattr(
        "benchmarks.memory_compare.run_queries.query_backend", lambda *args: (["r"], [])
    )
    try:
        execute(index, tmp_path, directory, fresh=source)
    finally:
        sys.modules.pop(module, None)
    assert not (directory / "summary.json").exists()
    assert not (directory / "paired.json").exists()
    assert blind_pool(directory) == 1
