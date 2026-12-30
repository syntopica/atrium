"""Local feedback exercises the registered tool and real daily logs."""

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from stat import S_IMODE
from threading import Barrier

import pytest
from mcp.server.mcpserver.exceptions import ToolError

import atrium.adapters.atrium_context as adapter
from atrium.adapters.mcp_server import MCP


@pytest.mark.parametrize(
    "destination",
    ["private", "disabled", "relative", "state", "instance", "archive", "shared", "file"],
)
def test_local_feedback_publication(tmp_path, monkeypatch, destination):
    tool = {item.name: item for item in asyncio.run(MCP.list_tools())}["atrium_feedback"]
    assert tool.annotations.read_only_hint is False
    assert tool.annotations.idempotent_hint is True
    state = tmp_path / "state"
    instance = tmp_path / "instance"
    instance.mkdir()
    (instance / "syntopica.config.json").write_text('{"conversations":{"path":"../archive"}}')
    monkeypatch.setenv("SYNTOPICA_DATA", str(instance))
    monkeypatch.setenv("ATRIUM_STATE", str(state))
    directory = tmp_path / "feedback"
    if destination == "state":
        directory.symlink_to(state, target_is_directory=True)
        directory /= "feedback"
    elif destination in ("instance", "archive"):
        directory = tmp_path / destination / "feedback"
    elif destination == "shared":
        directory.mkdir()
        directory.chmod(0o750)
    elif destination == "file":
        directory.touch()
    if destination == "disabled":
        monkeypatch.delenv("ATRIUM_FEEDBACK_DIR", raising=False)
    else:
        value = "relative" if destination == "relative" else str(directory)
        monkeypatch.setenv("ATRIUM_FEEDBACK_DIR", value)

    evidence = [
        {"record_id": key * 64, "source_sha256": "c" * 64, "text": "private excerpt"}
        for key in ("a", "b")
    ]
    reply = {"query": "private question", "index_status": "ready", "evidence": evidence}
    monkeypatch.setattr(adapter, "request_context_service", lambda *_: reply.copy())
    answer = adapter.atrium_context("private question")

    def rate(rating, key="a"):
        args = {"request_id": answer["request_id"], "rating": rating, "record_id": key * 64}
        return asyncio.run(MCP.call_tool("atrium_feedback", args)).structured_content

    if destination != "private":
        with pytest.raises(ToolError, match=r"disabled|unavailable") as error:
            rate("helpful")
        assert str(tmp_path) not in str(error.value)
        assert "conflict" not in str(error.value)
        assert not directory.is_dir() or not list(directory.iterdir())
    else:
        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(executor.map(rate, ["helpful"] * 4))
        assert results.count({"status": "recorded"}) == 1
        assert results.count({"status": "duplicate"}) == 3
        (path,) = directory.iterdir()
        assert S_IMODE(directory.stat().st_mode) == 0o700
        assert S_IMODE(path.stat().st_mode) == 0o600
        contents = path.read_text()
        assert "private" not in contents
        assert json.loads(contents)["rating"] == "helpful"
        with pytest.raises(ToolError, match="conflict"):
            rate("outdated")
        assert path.read_text() == contents
        start = Barrier(2, timeout=5)

        def compete(rating):
            start.wait()
            return rate(rating, "b")

        with ThreadPoolExecutor(max_workers=2) as executor:
            attempts = {
                rating: executor.submit(compete, rating) for rating in ("irrelevant", "outdated")
            }
        (winner,) = set(directory.iterdir()) - {path}
        winning_rating = json.loads(winner.read_text())["rating"]
        assert attempts.pop(winning_rating).result() == {"status": "recorded"}
        with pytest.raises(ToolError, match="conflict"):
            attempts.popitem()[1].result()
        args = {"request_id": answer["request_id"], "rating": "missing"}
        missing = asyncio.run(MCP.call_tool("atrium_feedback", args))
        assert missing.structured_content == {"status": "recorded"}
        assert len(list(directory.iterdir())) == 3

        for timestamp in (None, "invalid", "2026-12-30T12:00:00", "2026-12-30T12:00:00+01:00"):
            damaged = json.dumps({**json.loads(contents), "ts": timestamp}).encode()
            path.write_bytes(damaged)
            with pytest.raises(ToolError, match="unavailable"):
                rate("helpful")
            assert path.read_bytes() == damaged

    assert adapter.atrium_context("private question")["evidence"] == answer["evidence"] == evidence
