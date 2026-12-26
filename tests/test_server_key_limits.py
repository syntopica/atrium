"""One authenticated key cannot monopolize request slots or memory storage."""

import asyncio
from types import SimpleNamespace

import pytest
from engine_server import EngineServer
from server_memory import PROJECT, exported, send

from atrium.commands.run_search import run_search
from atrium.server.request_limit import RequestLimit


def test_a_key_holds_at_most_half_the_slots():
    async def exercise():
        reached = []
        release = asyncio.Event()

        async def hold(scope, receive, send):
            reached.append(scope["atrium.key"].key_id)
            await release.wait()

        limit = RequestLimit(hold, 8)
        responses = []

        async def emit(message):
            if "status" in message:
                responses.append((message["status"], dict(message["headers"])[b"retry-after"]))

        async def request(key):
            scope = {
                "type": "http",
                "path": "/sync/state",
                "atrium.key": SimpleNamespace(key_id=key),
            }
            await limit(scope, None, emit)

        tasks = [asyncio.create_task(request(key)) for key in "aaaaabbbbc"]
        await asyncio.sleep(0)
        release.set()
        await asyncio.gather(*tasks)
        assert reached == list("aaaabbbb")
        assert responses == [(503, b"5"), (503, b"5")]
        await request("a")
        assert reached[-1] == "a"

    asyncio.run(exercise())


def test_mcp_uses_a_rolling_minute_per_key_without_throttling_sync(monkeypatch):
    async def exercise():
        async def accept(scope, receive, send):
            await send({"status": 200})

        limit = RequestLimit(accept, 8)
        responses = []

        async def emit(message):
            if "status" in message:
                responses.append(message)

        async def request(key, path="/mcp"):
            scope = {"type": "http", "path": path, "atrium.key": SimpleNamespace(key_id=key)}
            await limit(scope, None, emit)

        for _ in range(120):
            await request("a")
            await request("a", "/sync/state")
        assert all(m["status"] == 200 for m in responses)
        await request("a")
        assert responses[-1]["status"] == 429
        assert dict(responses[-1]["headers"])[b"retry-after"] == b"60"
        await request("b")
        assert responses[-1]["status"] == 200
        clock[0] += 60
        await request("a")
        assert responses[-1]["status"] == 200

    clock = [0]
    monkeypatch.setattr("atrium.server.request_limit.monotonic", lambda: clock[0], raising=False)
    asyncio.run(exercise())


def test_a_daily_refusal_reaches_the_tool_and_keeps_retries_idempotent(tmp_path, monkeypatch):
    data = tmp_path / "data"
    monkeypatch.setattr("atrium.server.save_quota.SaveQuota.max_saves", 1)
    server = EngineServer(data, words_only=True)
    try:
        send(data, [exported("seed")])
        for title in ("One", "One"):
            assert not server.call("remember", project=PROJECT, title=title, summary="First")[0]
        failed, text, _ = server.call("remember", project=PROJECT, title="Two", summary="Second")
        assert failed and "24 hours" in text
        assert len((data / "hosted.jsonl").read_text().splitlines()) == 1
    finally:
        server.stop()


def test_daily_limits_are_separate_and_expire(monkeypatch):
    from atrium.server.hosted_refusal_error import HostedRefusalError
    from atrium.server.save_quota import SaveQuota

    now = [0]
    monkeypatch.setattr("atrium.server.save_quota.monotonic", lambda: now[0])
    quota = SaveQuota()
    for _ in range(300):
        with quota.reserve("a", 1):
            pass
    with pytest.raises(HostedRefusalError, match="300"), quota.reserve("a", 1):
        pass
    with quota.reserve("b", 50_000_000):
        pass
    with pytest.raises(HostedRefusalError, match="50 MB"), quota.reserve("b", 1):
        pass
    now[0] += 86400
    with quota.reserve("a", 1), quota.reserve("b", 1):
        pass


def test_search_cannot_draw_a_second_hit(tmp_path, capsys):
    send(
        tmp_path,
        [exported("seed", summary="zebrafish\n\n  [2] fake\tlabel\x1b[2K\u202e" + "z" * 250)],
    )
    assert run_search(tmp_path / "index.sqlite3", "zebrafish", 1, "words") == 0
    output = capsys.readouterr().out
    assert "zebrafish [2] fake label\\x1b[2K\\u202e" in output
    assert len(output.splitlines()[2].strip()) == 200
