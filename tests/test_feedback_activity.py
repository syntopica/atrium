"""Aggregate submissions without inferring support from exposure."""

import json

import pytest

from benchmarks.feedback.activity import activity


class TestActivity:
    @staticmethod
    def _event(directory, request, rating, record="a", revision="b", rank=1):
        key = request * 32
        target = record * 64
        event = {
            "schema_version": 1,
            "ts": "2026-12-31T12:00:00Z",
            "request_id": key,
            "provenance": "observation" if rating == "cited" else "agent",
            "rating": rating,
            "record_id": target,
            "source_sha256": revision * 64,
            "rank": rank,
        }
        (directory / f"{key}-{target}.json").write_text(json.dumps(event))

    def test_exact_revision_and_request_denominators(self, tmp_path):
        self._event(tmp_path, "1", "helpful")
        self._event(tmp_path, "1", "irrelevant", "c", rank=2)
        self._event(tmp_path, "2", "irrelevant", revision="d")
        self._event(tmp_path, "3", "outdated", "d")
        self._event(tmp_path, "4", "cited")
        assert activity(tmp_path)["mixed_relevance"] == 0
        self._event(tmp_path, "5", "irrelevant")
        assert activity(tmp_path) == {
            "judgments": 5,
            "rated_requests": 4,
            "requests_with_helpful": 1,
            "ratings": {"helpful": 1, "irrelevant": 3, "outdated": 1},
            "primary_revisions": 4,
            "mixed_relevance": 1,
            "outdated_at_one": 1,
            "outdated_revisions": 1,
            "repeated_outdated_revisions": 0,
            "outdated_and_helpful_revisions": 0,
            "ratings_at_one": {"helpful": 1, "irrelevant": 2, "outdated": 1},
            "requests_with_helpful_and_irrelevant": 1,
            "citations": 1,
        }

    def test_invalid_vote_rejects_entire_report(self, tmp_path):
        self._event(tmp_path, "1", "helpful")
        self._event(tmp_path, "2", "untrusted")
        with pytest.raises(ValueError):
            activity(tmp_path)

    def test_outdated_reports_separate_revisions_and_repeated_flags(self, tmp_path):
        self._event(tmp_path, "1", "outdated")
        self._event(tmp_path, "2", "outdated", rank=2)
        self._event(tmp_path, "3", "helpful")
        self._event(tmp_path, "4", "outdated", revision="d")
        self._event(tmp_path, "5", "helpful", record="c", revision="d")
        self._event(tmp_path, "6", "cited", revision="d")
        report = activity(tmp_path)
        assert report["outdated_revisions"] == 2
        assert report["repeated_outdated_revisions"] == 1
        assert report["outdated_and_helpful_revisions"] == 1
