"""A blind reviewer judges the actual excerpts, including truncated support."""

import json

import numpy as np
import pytest
from context_corpus import corpus as corpus  # noqa: PLC0414

from atrium.store.write_vectors import write_vectors
from benchmarks.memory_compare.blind_pool import blind_pool
from benchmarks.memory_compare.policy_trials import policy_trials
from benchmarks.memory_compare.score_blind import score_blind


class TestPolicyTrials:
    def score(self, query, texts, deadline):
        return [-0.2 if "fabricated" in query else 1.0] * len(texts)

    def test_blind_control_and_abstention(self, tmp_path, corpus, monkeypatch):
        connection, project, _, index = corpus
        from atrium.ingest.to_note_records import to_note_records
        from atrium.store.write_conversation import write_conversation

        vector = np.zeros((1, 384), dtype=np.float32)
        vector[0, 0] = 1
        with connection:
            for path, text in [
                ("root.md", "citrus fabricated [[extra]]"),
                ("extra.md", "A" * 600 + " lime"),
            ]:
                notes = list(to_note_records({"path": path, "text": text, "sha256": "a" * 64}))
                write_conversation(connection, path, notes)
                write_vectors(connection, [(notes[0].record_id, notes[0].text)], vector)
        for split in ("acceptance-2026-10-11", "holdout-2026-10-15"):
            folder = tmp_path / split
            folder.mkdir()
            (folder / "labeled.jsonl").write_text(json.dumps({"question": "previous"}))
        fresh = tmp_path / "fresh"
        fresh.write_text(json.dumps({"independent": True, "questions": ["citrus", "fabricated"]}))
        controls = tmp_path / "controls"
        controls.write_text(
            json.dumps([{"workspace": str(project), "negative": x} for x in [False, True]])
        )

        def freeze(questions, directory):
            np.save(directory / "queries.npy", np.repeat(vector, len(questions), axis=0))
            return {}

        monkeypatch.setattr("benchmarks.memory_compare.policy_trials.freeze_queries", freeze)
        monkeypatch.setattr("benchmarks.memory_compare.policy_trials.CrossEncoder", lambda: self)
        output = tmp_path / "comparison"
        policy_trials(index, tmp_path, output, fresh, controls, "words")
        blind_pool(output)
        sheet = json.loads((output / "review.json").read_text())
        for item in sheet:
            for group in item["sources"]:
                for passage in group:
                    passage["answer_bearing"] = (
                        item["question"] == "citrus" and "lime" in passage["text"]
                    )
        marked = tmp_path / "marked"
        marked.write_text(json.dumps(sheet))
        result = score_blind(output, marked)
        assert score_blind(output, marked, verify=True) == result
        assert result["controls"]["atrium_reranked"]["false_positives"] == 1
        assert result["controls"]["abstention"]["false_positives"] == 0
        assert result["paired_positive"]["blind/atrium_reranked-minus-budget"]["recall_delta"] == 1
        assert result["passage"]["atrium_reranked"]["blind/all"]["hits"] == 1
        assert (
            result["controls"]["budget"]["evidence_chars"]
            < result["controls"]["atrium_reranked"]["evidence_chars"]
        )
        assert result["passage"]["budget"]["blind/all"]["hits"] == 0
        assert "reservation" in result["controls"]
        from benchmarks.memory_compare.check_policies import check_policies

        old = json.loads((output / "manifest.json").read_text())
        policies = old["protocol"]["policies"]
        del policies["reservation"]
        for settings in policies.values():
            del settings["reserve_history"]
        check_policies(output, old)
        policies["diversity"]["diverse_links"] = False
        with pytest.raises(ValueError, match="policy settings changed"):
            check_policies(output, old)
        (output / "controls.json").write_text("[]")
        with pytest.raises(ValueError, match="changed"):
            score_blind(output, marked, verify=True)

    def test_pending_erasure_cannot_enter_review(self, tmp_path, corpus, monkeypatch):
        from atrium.erase.erased_conversations_file import erased_conversations_file
        from atrium.store.erasure_unfinished_error import ErasureUnfinishedError
        from benchmarks.memory_compare.prepare_snapshot import prepare_snapshot

        _, _, state, index = corpus
        monkeypatch.setenv("ATRIUM_STATE", str(state))
        erased_conversations_file(state).write_text("history\n")
        with pytest.raises(ErasureUnfinishedError):
            prepare_snapshot(index, tmp_path / "blind")
        assert not (tmp_path / "blind/corpus.jsonl").exists()
