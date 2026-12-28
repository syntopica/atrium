"""Both ends restrict diagnostic fields to safe counters and known results."""

from atrium.hosted.hosted_context_answer import hosted_context_answer
from atrium.server.hosted_context_response import hosted_context_response


class TestHostedDiagnostics:
    def test_sanitize_each_direction(self, tmp_path, monkeypatch):
        safe = {
            "pass": "rerank",
            "ms": 122,
            "candidates": 4,
            "scored": 2,
            "reused": 1,
            "stop_reason": "deadline",
            "applied": False,
        }
        unsafe = {**safe, "scope": "/private/project", "query": "unpublished", "error": "details"}
        steps = [
            unsafe,
            {"pass": "history", "ms": True, "scope": "secret", "stop_reason": "arbitrary"},
            {"pass": "unknown"},
        ]
        source = {
            "steps": steps,
            "evidence": [],
            "warnings": [],
            "retired": [],
            "index_status": "ready",
            "requires_live_verification": True,
            "truncated": False,
        }
        answer = hosted_context_response(source)
        assert answer["steps"] == [safe, {"pass": "history"}]
        monkeypatch.setattr(
            "atrium.hosted.hosted_context_answer.hosted_connection", lambda _: object()
        )
        monkeypatch.setattr(
            "atrium.hosted.hosted_context_answer.call_hosted_tool", lambda *_: source
        )
        for payload, expected in [
            (steps, answer["steps"]),
            (None, []),
            ({"bad": 1}, []),
            (
                [{"pass": "rerank", "stop_reason": "private", "applied": "yes", "scored": -1}],
                [{"pass": "rerank"}],
            ),
        ]:
            source["steps"] = payload
            result = hosted_context_answer("q", None, 8, 16000, "auto", tmp_path)
            assert result["steps"] == expected

    def test_a_clipped_legacy_miss_is_inconclusive(self, tmp_path, monkeypatch):
        monkeypatch.setattr(
            "atrium.hosted.hosted_context_answer.hosted_connection", lambda _: object()
        )
        monkeypatch.setattr(
            "atrium.hosted.hosted_context_answer.call_hosted_tool",
            lambda *_: {"warnings": ["no_matches"], "evidence": []},
        )
        for size in (4000, 4001):
            response = hosted_context_answer("x" * size, None, 8, 16000, "auto", tmp_path)
            assert ("no_matches" in response["warnings"]) is (size == 4000)
            assert ("hosted_query_truncated" in response["warnings"]) is (size > 4000)
