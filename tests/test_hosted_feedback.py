"""Private hosted feedback over the real HTTP transport."""

import json
from urllib.error import HTTPError

import pytest
from engine_server import EngineServer, filled
from fake_models import install_fake_models
from hosted_memory import rpc, session_key
from server_memory import access_key

from atrium.server.feedback.hosted_judgment import hosted_judgment
from atrium.server.feedback.receipts import Receipts
from atrium.server.read_keys import read_keys
from atrium.server.revoke_key import revoke_key


class TestHostedFeedback:
    @pytest.fixture(autouse=True)
    def setup(self, tmp_path, monkeypatch, request):
        install_fake_models(monkeypatch)
        self.directory = tmp_path / "feedback"
        monkeypatch.setenv("ATRIUM_FEEDBACK_DIR", str(self.directory))
        if not getattr(request, "param", True):
            monkeypatch.delenv("ATRIUM_FEEDBACK_DIR")
        self.server = EngineServer(filled(tmp_path / "data"))
        yield
        self.server.stop()

    def context(self):
        self.server.key = session_key(self.server, "writer", ("read", "feedback"))
        failed, text, answer = self.server.call(
            "context", query="durable decision beta syntheticquestion"
        )
        assert not failed, text
        self.request = answer["request_id"]
        return answer["evidence"]

    def submit(self, items):
        return self.server.call("feedback", request_id=self.request, items=items)

    @pytest.mark.parametrize("setup", [False], indirect=True)
    def test_disabled(self):
        self.server.key = session_key(self.server, "writer", ("read", "feedback"))
        tools = rpc(self.server, self.server.key, "tools/list", {})
        assert "feedback" not in {tool["name"] for tool in tools["tools"]}
        assert "request_id" not in self.server.call("context", query="beta")[2]

    def test_isolation(self):
        reader = self.server.key
        assert "request_id" not in self.server.call("context", query="beta")[2]
        self.context()
        writer = self.server.key
        for key in (
            reader,
            session_key(self.server, "other", ("read", "feedback")),
        ):
            self.server.key = key
            assert self.submit([{"rating": "missing"}])[0]
        self.server.key = writer
        revoke_key(self.server.data, "writer")
        with pytest.raises(HTTPError) as error:
            self.submit([{"rating": "missing"}])
        assert error.value.code == 401
        assert not list(self.directory.glob("*"))

    def test_feedback_requires_read_before_issuance(self):
        ledger = self.server.data / "keys.jsonl"
        original = ledger.read_bytes()
        with pytest.raises(ValueError, match="read"):
            session_key(self.server, "blind", ("feedback",))
        assert ledger.read_bytes() == original

    def test_legacy_permission_vocabulary(self):
        self.context()
        data = self.server.data
        adds = [json.loads(line) for line in (data / "keys.jsonl").read_bytes().splitlines()]
        assert all(set(event["permissions"]) <= {"read", "remember", "sync"} for event in adds)
        assert adds[-1]["allow_feedback_v1"] is True
        assert adds[-1]["permissions"] == ["read"]
        keys = read_keys(data).values()
        assert [key.name for key in keys if "feedback" in key.permissions] == ["writer"]
        revoke_key(data, "writer")
        assert all(key.name != "writer" for key in read_keys(data).values())

    @pytest.mark.parametrize(
        "changes",
        [
            {"allow_feedback_v1": 1},
            {"allow_feedback_v1": "true"},
            {"allow_feedback_v1": None},
            {"allow_feedback_v1": True, "permissions": ["remember"]},
            {"permissions": ["read", "feedback"]},
        ],
    )
    def test_invalid_feedback_grant(self, changes):
        ledger = self.server.data / "keys.jsonl"
        event = json.loads(ledger.read_bytes().splitlines()[-1])
        ledger.write_text(json.dumps(event | changes) + "\n")
        with pytest.raises(ValueError, match="damaged"):
            read_keys(self.server.data)

    def test_expiry(self, monkeypatch):
        monkeypatch.setattr("atrium.server.feedback.receipts.monotonic", lambda: 10)
        self.context()
        monkeypatch.setattr("atrium.server.feedback.receipts.monotonic", lambda: 1810)
        assert self.submit([{"rating": "missing"}])[0]
        assert not list(self.directory.glob("*"))

    def test_retry_and_removal(self):
        first, second, *_ = self.context()
        pair = {
            "rating": "preferred",
            "record_id": first["record_id"],
            "over_record_id": second["record_id"],
        }
        miss = {"rating": "missing", "found_record_id": "c" * 64, "found_source_sha256": "d" * 64}
        assert self.submit([pair, miss])[2] == {"statuses": ["recorded", "recorded"]}
        assert self.submit([pair, {"rating": "missing"}])[2] == {
            "statuses": ["duplicate", "conflict"]
        }
        files = list(self.directory.glob("*.json"))
        events = {
            event["rating"]: event for event in map(json.loads, (p.read_bytes() for p in files))
        }
        assert events["preferred"]["over_rank"] == 2
        assert events["preferred"]["over_source_sha256"] == second["source_sha256"]
        assert len(first["source_sha256"]) == 32
        assert events["preferred"]["source_sha256"] == first["source_sha256"]
        assert events["missing"]["found_verified"] is False
        writer = self.server.key
        self.server.stop()
        self.server = EngineServer(self.server.data)
        self.server.key = writer
        assert self.submit([pair, miss])[0]
        assert len(list(self.directory.glob("*.json"))) == 2
        for path in self.server.data.glob("access-*.jsonl"):
            assert b"syntheticquestion" not in path.read_bytes()
        for path in files:
            assert b"syntheticquestion" not in path.read_bytes()
            assert first["text"] not in path.read_text()
            path.unlink()
        assert not list(self.directory.iterdir())
        assert self.submit([pair, miss])[0]
        assert not list(self.directory.iterdir())

    def test_validate_before_publish(self):
        first = self.context()[0]["record_id"]
        good = {"rating": "helpful", "record_id": first}
        for items in (
            [],
            [good] * 21,
            [good, {"rating": "missing", "note": "unsafe"}],
            [
                good,
                {"rating": "missing", "found_record_id": first, "found_source_sha256": "d" * 64},
            ],
            [
                good,
                {"rating": "missing", "found_record_id": "unsafe", "found_source_sha256": "d" * 64},
            ],
            [good, {"rating": "outdated", "record_id": "c" * 64}],
            [good, {**good, "rating": "preferred", "over_record_id": first}],
        ):
            assert self.submit(items)[0]
        assert not list(self.directory.glob("*"))
        assert self.submit([good] * 20)[2] == {"statuses": ["recorded"] + ["duplicate"] * 19}

    def test_receipt_capacity_and_privacy(self):
        cache = Receipts(capacity=1)
        key = access_key()
        answer = {
            "index_status": "ready",
            "warnings": ["lexical_budget_exhausted"],
            "query": "syntheticquestion",
            "evidence": [
                {"text": "private excerpt", "record_id": "a" * 64, "source_sha256": "b" * 64}
            ],
        }
        first = cache.issue(key, answer)
        second = cache.issue(key, answer)
        assert first != second
        with pytest.raises(ValueError):
            cache.lookup(key, first)
        payload = cache.lookup(key, second)
        assert payload["incomplete"]
        with pytest.raises(ValueError):
            hosted_judgment(payload, {"rating": "missing"})
        assert "syntheticquestion" not in repr(payload)
        assert "private excerpt" not in repr(payload)
        answer["evidence"][0]["source_sha256"] = "invalid"
        assert cache.issue(key, answer) is None
