"""Expired hosted questions release their place and never start another stage."""

import json
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

import pytest
from engine_server import EngineServer, filled, waited
from fake_models import install_fake_models

from atrium.context.context_deadline_error import ContextDeadlineError
from atrium.hosted.call_hosted_tool import call_hosted_tool
from atrium.server.tools import hosted_context
from atrium.server.turn_lock import TurnLock
from atrium.sync.connection import Connection
from atrium.sync.sync_error import SyncError


class TestHostedDeadline:
    def test_expired_ticket_never_enters_an_idle_lock(self):
        lock = TurnLock()
        with pytest.raises(ContextDeadlineError), lock.until(time.monotonic() - 1):
            pytest.fail("an expired request entered the model")
        with lock.until(time.monotonic() + 1):
            assert lock._taken - lock._serving == 1

    def test_a_cancelled_waiter_never_blocks_following_turns(self):
        lock = TurnLock()
        order = []

        def question(name, duration):
            with lock.until(time.monotonic() + duration):
                order.append(name)

        with ThreadPoolExecutor(max_workers=3) as pool:
            with lock:
                first = pool.submit(question, "before", 5)
                waited(lambda: lock._taken == 2 or first.done())
                expired = pool.submit(question, "expired", 0.05)
                waited(lambda: lock._taken == 3 or expired.done())
                last = pool.submit(question, "after", 5)
                with pytest.raises(ContextDeadlineError):
                    expired.result(timeout=2)
                assert order == []
            first.result(timeout=2)
            last.result(timeout=2)
        assert order == ["before", "after"]
        assert lock._taken == lock._serving

    def test_hosted_queue_stops_while_another_turn_is_still_held(self, tmp_path, monkeypatch):
        install_fake_models(monkeypatch)
        server = EngineServer(filled(tmp_path / "data"))
        lookup = Mock(wraps=hosted_context.context_from_index)
        monkeypatch.setattr(hosted_context, "context_from_index", lookup)
        monkeypatch.setattr(hosted_context, "hosted_wait_s", lambda _: 0.05)
        try:
            with ThreadPoolExecutor() as pool, server.app.state.engine.lock:
                request = pool.submit(server.call, "context", query="private-sentinel")
                error, text, result = request.result(timeout=2)
                assert error and result is None
                assert "timed out" in text
                assert "private-sentinel" not in text
                lookup.assert_not_called()
                log = next(server.data.glob("access-*.jsonl")).read_text()
                assert "private-sentinel" not in log
                assert json.loads(log.splitlines()[-1])["status"] == 504
            monkeypatch.setattr(hosted_context, "hosted_wait_s", lambda _: 5)
            assert not server.call("context", query="beta")[0]
        finally:
            server.stop()

    def test_expiry_during_matrix_read_leaves_the_client_fallback_available(
        self, tmp_path, monkeypatch
    ):
        install_fake_models(monkeypatch)
        server = EngineServer(filled(tmp_path / "data"))
        clock = Mock()
        clock.monotonic.return_value = time.monotonic()
        monkeypatch.setattr(hosted_context, "time", clock)
        monkeypatch.setattr("atrium.context.context_deadline_error.time", clock)
        lookup = Mock()
        monkeypatch.setattr(hosted_context, "context_from_index", lookup)

        def late_matrix(generation):
            clock.monotonic.return_value += 30
            return None, []

        monkeypatch.setattr(server.app.state.engine.holder, "current", late_matrix)
        try:
            with pytest.raises(SyncError, match="refused the context request"):
                call_hosted_tool(
                    Connection(server.url, server.key, {}), "context", {"query": "beta"}, 5
                )
            lookup.assert_not_called()
        finally:
            server.stop()

    def test_words_only_uses_the_same_absolute_deadline(self, tmp_path, monkeypatch):
        install_fake_models(monkeypatch)
        server = EngineServer(filled(tmp_path / "data"), words_only=True)
        lookup = Mock(wraps=hosted_context.context_from_index)
        monkeypatch.setattr(hosted_context, "context_from_index", lookup)
        monkeypatch.setattr(hosted_context, "hosted_wait_s", lambda _: 4)
        try:
            started = time.monotonic()
            assert not server.call("context", query="beta")[0]
            assert started + 4 <= lookup.call_args.kwargs["deadline"] <= time.monotonic() + 4
        finally:
            server.stop()

    def test_expiry_during_sync_check_never_reports_success(self, tmp_path, monkeypatch):
        install_fake_models(monkeypatch)
        server = EngineServer(filled(tmp_path / "data"))
        clock = Mock()
        clock.monotonic.return_value = time.monotonic()
        monkeypatch.setattr(hosted_context, "time", clock)
        monkeypatch.setattr("atrium.context.context_deadline_error.time", clock)

        def late_sync(data):
            clock.monotonic.return_value += 30
            return []

        monkeypatch.setattr(hosted_context, "sync_warnings", late_sync)
        try:
            error, text, result = server.call("context", query="beta")
            assert error and result is None and "timed out" in text
        finally:
            server.stop()
