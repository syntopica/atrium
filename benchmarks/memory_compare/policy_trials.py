"""Run an Atrium-only blind experiment without instantiating vendor clients."""

import hashlib
import json
from contextlib import closing
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

import numpy as np
import onnxruntime

from atrium.context.load_dense_matrix import load_dense_matrix
from atrium.rerank.cross_encoder import CrossEncoder
from atrium.store.open_store import open_store
from benchmarks.memory_compare.cached_embedder import CachedEmbedder
from benchmarks.memory_compare.freeze_independent import freeze_independent
from benchmarks.memory_compare.freeze_queries import freeze_queries
from benchmarks.memory_compare.policy_calls import policy_calls
from benchmarks.memory_compare.policy_controls import policy_controls
from benchmarks.memory_compare.prepare_snapshot import prepare_snapshot
from benchmarks.memory_compare.single_thread_session import single_thread_session
from benchmarks.memory_compare.trial_policies import TRIAL_POLICIES


def policy_trials(  # noqa: PLR0913, PLR0917 -- mirrors the offline CLI inputs
    index: Path, evaluations: Path, directory: Path, fresh: Path, controls: Path, lane: str
) -> None:
    """Freeze scope and controls before any trial, withholding negative labels from ranking."""
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    questions = freeze_independent(fresh, evaluations, directory)
    rows = policy_controls(controls, len(questions))
    (directory / "controls.json").write_text(json.dumps(rows))
    manifest = prepare_snapshot(index, directory)
    if lane == "words":
        # No model or fabricated embeddings for a lexical-only trial.
        np.save(directory / "queries.npy", np.empty((len(questions), 0), dtype=np.float32))
        manifest["query_dimensions"] = 0
    else:
        manifest.update(freeze_queries(questions, directory))
    matrix = load_dense_matrix(directory / "matrix.npz")
    if matrix is None or not manifest["records"]:
        raise ValueError("a nonempty snapshot is required")
    vectors = np.load(directory / "queries.npy", allow_pickle=False)
    queries = {q["question"]: v for q, v in zip(questions, vectors, strict=True)}
    factory = single_thread_session(onnxruntime.InferenceSession)
    with (
        closing(open_store(directory / "snapshot.sqlite3", read_only=True)) as connection,
        patch.object(onnxruntime, "InferenceSession", factory),
    ):
        reranker = CrossEncoder()
        reranker.score("warmup", ["Warm up the local model."], float("inf"))
        policy_calls(
            questions,
            [row["workspace"] for row in rows],
            connection,
            directory / "results.jsonl",
            lane=lane,
            state=directory,
            dense_matrix=matrix,
            embedder=CachedEmbedder({}, queries),
            reranker=reranker,
            limit=8,
            max_chars=16000,
        )
    manifest["protocol"] = {
        "judging": "blind",
        "k": 8,
        "lane": lane,
        "policies": {name: asdict(policy) for name, policy in TRIAL_POLICIES.items()},
    }
    manifest["hashes"] = {
        name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
        for name in (
            "questions.json",
            "queries.npy",
            "results.jsonl",
            "question_hashes.json",
            "controls.json",
        )
    }
    (directory / "manifest.json").write_text(json.dumps(manifest, indent=2))
