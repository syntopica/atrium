"""The command line answers from the memory server, and from this computer when it fails."""

import json
import os
import subprocess
from pathlib import Path

import pytest
from engine_server import EngineServer, filled
from fake_models import install_fake_models
from server_memory import PROJECT, send

from atrium.commands.run_recall import run_recall
from atrium.commands.run_search import run_search
from atrium.context import run_context_cli as module
from atrium.hosted.hosted_context_answer import hosted_context_answer
from atrium.hosted.hosted_wait_s import hosted_wait_s
from atrium.recall.run_file_context_cli import run_file_context_cli
from atrium.state.state_directory import state_directory
from atrium.store.open_store import open_store

QUESTION = "the durable decision of beta"


@pytest.fixture
def server(tmp_path, monkeypatch):
    install_fake_models(monkeypatch)
    opened = EngineServer(filled(tmp_path / "data"))
    yield opened
    opened.stop()


@pytest.fixture
def project():
    """The repository on this computer whose records the server holds."""
    folder = Path.home() / "p" / "demo"
    subprocess.run(["git", "init", "-q", folder], check=True)
    return folder


@pytest.fixture
def state():
    folder = state_directory({}, Path("/"))
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def choose(url, key="invented", body=None):
    """Write the configuration that sends this computer's questions to ``url``."""
    folder = Path.home() / ".config" / "atrium"
    folder.mkdir(parents=True, exist_ok=True)
    command = folder / "headers"
    answer = json.dumps({"Authorization": f"Bearer {key}"}) if body is None else body
    command.write_text(f"#!/bin/sh\necho '{answer}'\n")
    command.chmod(0o700)
    settings = {"url": url, "headers_command": "~/.config/atrium/headers"}
    (folder / "hosted.json").write_text(json.dumps(settings))


def ask(state, project, capsys, lane="dense"):
    code = module.run_context_cli(state / "index.sqlite3", QUESTION, project, 4, 1400, lane, state)
    assert code == 0
    printed = capsys.readouterr()
    return json.loads(printed.out), printed.err


def local_answer(monkeypatch):
    """Stand in for the resident service; return the waits it was given."""
    waits = []

    def served(socket_path, request, timeout):
        waits.append(timeout)
        return {"index_status": "ready", "evidence": [], "warnings": [], "steps": []}

    monkeypatch.setattr(module, "request_context_service", served)
    return waits


@pytest.mark.parametrize("lane", ["auto", "dense", "words"])
def test_context_comes_from_the_server_in_the_local_contract(server, state, project, capsys, lane):
    choose(server.url, server.key)
    answer, _ = ask(state, project, capsys, lane)
    assert answer["served_by"] == "hosted"
    assert answer["route"]["configured_reader"] == "hosted"
    assert answer["route"]["local_index_present"] is False
    assert answer["route"]["fallback_reason"] is None
    assert answer["freshness"]["source_age_seconds"] is None
    assert answer["index_status"] == "ready"
    assert "beta" in answer["evidence"][0]["text"]
    assert answer["scope"]["workspace"] == PROJECT
    assert answer["steps"][-1]["stop_reason"] == "complete"
    assert all("scope" not in step for step in answer["steps"])
    # The first is this home without an instance, the second the server's own.
    expected = {"configuration_legacy_default", "curated_semantic_layer_empty"}
    assert set(answer["warnings"]) <= expected
    assert answer["request_id"]
    assert answer["configuration"]
    assert server.key not in json.dumps(answer)


@pytest.mark.parametrize("lane", ["auto", "dense"])
def test_the_client_outwaits_the_time_the_server_works_to(state, project, monkeypatch, lane):
    waits = []

    def called(connection, name, arguments, timeout):
        waits.append(timeout)
        return {"evidence": [], "warnings": [], "route": None}

    monkeypatch.setattr("atrium.hosted.hosted_context_answer.call_hosted_tool", called)
    choose("http://127.0.0.1:1")
    answer = hosted_context_answer(QUESTION, project, 4, 1400, lane, state)
    assert answer["route"]["requested_lane"] == lane
    assert waits == [hosted_wait_s(lane) + 1.0]


def test_a_project_the_server_does_not_know_is_an_empty_history(server, state, capsys):
    other = Path.home() / "p" / "other"
    subprocess.run(["git", "init", "-q", other], check=True)
    choose(server.url, server.key)
    answer, _ = ask(state, other, capsys)
    assert answer["served_by"] == "hosted"
    assert answer["evidence"] == []


@pytest.mark.parametrize("broken", ["silent", "revoked", "damaged"])
def test_a_server_that_cannot_answer_leaves_the_question_to_this_computer(
    server, state, project, capsys, monkeypatch, broken
):
    waits = local_answer(monkeypatch)
    url = "http://127.0.0.1:1" if broken == "silent" else server.url
    choose(url, "not-a-key", "secret-output" if broken == "damaged" else None)
    answer, error = ask(state, project, capsys)
    assert answer["served_by"] == "service"
    assert answer["route"]["configured_reader"] == "hosted"
    assert answer["route"]["fallback_reason"] == "hosted_unavailable"
    assert "hosted_unavailable" in answer["warnings"]
    assert answer["degraded"] is True
    assert "answering from this computer" in error
    assert "not-a-key" not in error
    assert "secret-output" not in error
    assert 2.0 <= waits[0] < module._SERVICE_TIMEOUT_S


def test_only_the_default_instance_of_this_machine_asks_the_server(
    server, state, project, capsys, monkeypatch, tmp_path
):
    waits = local_answer(monkeypatch)
    local, _ = ask(state, project, capsys)  # nothing chosen
    assert local["route"]["configured_reader"] == "local"
    assert local["route"]["fallback_reason"] is None
    choose(server.url, server.key)
    ask(tmp_path / "another-instance", project, capsys)
    ask(state, project, capsys, "substring")
    monkeypatch.setenv("ATRIUM_STATE", str(state))
    answer, _ = ask(state, project, capsys)
    assert answer["served_by"] == "service"
    assert answer["route"]["configured_reader"] == "local"
    assert waits == [module._SERVICE_TIMEOUT_S] * 4


@pytest.mark.parametrize(
    ("lane", "limit", "budget", "reason"),
    [
        ("substring", 8, 400, "hosted_lane_unsupported"),
        ("auto", 21, 400, "hosted_limit_exceeded"),
        ("auto", 8, 40001, "hosted_max_chars_exceeded"),
    ],
)
def test_unsupported_request_reports_why_it_needs_the_missing_index(
    state, capsys, lane, limit, budget, reason
):
    choose("http://127.0.0.1:1")
    index = state / "index.sqlite3"
    assert module.run_context_cli(index, QUESTION, None, limit, budget, lane, state) == 1
    answer = json.loads(capsys.readouterr().out)
    assert answer["served_by"] == "in_process"
    assert answer["route"]["configured_reader"] == "hosted"
    assert answer["route"]["local_index_present"] is False
    assert answer["route"]["fallback_reason"] == reason
    assert answer["index_status"] == "unavailable"


@pytest.mark.parametrize("size", [4000, 4001])
def test_only_clipped_questions_warn_and_legacy_sync_is_not_source_age(
    state, monkeypatch, capsys, size
):
    calls = []

    def legacy(connection, name, arguments, timeout):
        calls.append((name, arguments["query"]))
        if name == "search":
            return {"result": []}
        return {"evidence": [], "warnings": ["hosted_sync_stale"], "index_status": "ready"}

    for adapter in ("hosted_context_answer", "hosted_search_hits"):
        monkeypatch.setattr(f"atrium.hosted.{adapter}.call_hosted_tool", legacy)
    choose("http://127.0.0.1:1")
    (state / "last-refresh").write_text("123456789")
    index = state / "index.sqlite3"
    query = "á" * (size - 9) + "exclude X"
    assert module.run_context_cli(index, query, None, 4, 500, "words", state) == 0
    answer = json.loads(capsys.readouterr().out)
    assert run_search(index, query, 4, "auto") == 0
    search = capsys.readouterr()
    assert calls == [("context", query[:4000]), ("search", query[:4000])]
    assert ("hosted_query_truncated" in answer["warnings"]) is (size > 4000)
    assert ("hosted_query_truncated" in search.err) is (size > 4000)
    assert answer["route"]["query_chars_sent"] == 4000
    assert answer["route"]["query_chars_requested"] == size
    assert answer["truncated"] is False
    assert "hosted_sync_stale" in answer["warnings"]
    assert answer["freshness"]["source_age_seconds"] is None
    assert answer["freshness"]["last_refresh"] is None
    assert "served_by=hosted" in search.err


def test_recall_lists_the_servers_episodes_without_a_local_index(server, state, project, capsys):
    choose(server.url, server.key)
    assert (
        run_recall(state / "index.sqlite3", project, 12, state / "archive", state / "last-refresh")
        == 0
    )
    printed = capsys.readouterr().out
    assert "2026-10-01" in printed
    assert "answering from this computer" not in printed
    assert "memory may be stale" not in printed


def test_recall_falls_back_to_the_local_index(state, project, capsys):
    choose("http://127.0.0.1:1")
    index = state / "index.sqlite3"
    assert run_recall(index, project, 12, state / "archive", state / "last-refresh") == 1
    open_store(index).close()
    assert run_recall(index, project, 12, state / "archive", state / "last-refresh") == 0
    assert "answering from this computer" in capsys.readouterr().out


def test_search_comes_from_the_server_then_from_this_computer(server, state, project, capsys):
    choose(server.url, server.key)
    index = state / "index.sqlite3"
    assert run_search(index, QUESTION, 3, "auto", project) == 0
    printed = capsys.readouterr().out
    assert "beta" in printed
    assert "answering from this computer" not in printed

    choose("http://127.0.0.1:1")
    assert run_search(index, QUESTION, 3, "auto", project) == 1
    failed = capsys.readouterr()
    assert not failed.out
    assert "fallback_reason=hosted_unavailable" in failed.err
    assert "served_by=unavailable" in failed.err
    assert "answering from this computer" not in failed.err
    assert run_file_context_cli(index, project / "src" / "cache.py", 3) == 1
    open_store(index).close()
    capsys.readouterr()
    assert run_search(index, QUESTION, 3, "auto", project) == 0
    local = capsys.readouterr()
    assert local.out.strip() == "no matches"
    assert "fallback_reason=hosted_unavailable" in local.err
    assert "served_by=in_process" in local.err
    assert run_search(index, QUESTION, 3, "words", project) == 0
    report = capsys.readouterr().err
    assert "served_by=in_process" in report
    assert "local_index_present=True" in report
    assert "fallback_reason=hosted_lane_unsupported" in report


def test_file_context_comes_from_the_server_then_from_this_computer(server, state, project, capsys):
    from hosted_memory import in_project

    record = in_project("delta", PROJECT)
    record.record["output"]["summary"] = "Reverted cache.py because it lost entries"
    send(server.data, [record])
    choose(server.url, server.key)
    index = state / "index.sqlite3"
    assert run_file_context_cli(index, project / "src" / "cache.py", 3) == 0
    found = json.loads(capsys.readouterr().out)
    assert found["workspace"] == PROJECT
    assert len(found["episodes"]) == 1
    assert "cache.py" in found["episodes"][0]["text"]
    assert found["episodes"][0]["superseded_by"] is None

    open_store(index).close()
    choose("http://127.0.0.1:1")
    assert run_file_context_cli(index, project / "src" / "cache.py", 3) == 0
    printed = capsys.readouterr()
    assert json.loads(printed.out)["episodes"] == []
    assert "answering from this computer" in printed.err


def test_the_hosted_file_lookup_refuses_a_blank_name_and_a_foreign_path(server):
    assert server.call("file_context", project="demo", file=" ")[0]
    assert server.call("file_context", project="/etc", file="a.py")[0]
    assert server.call("file_context", project="demo", file="README.md")[2] == {"result": []}


def test_a_test_never_reads_the_real_configuration():
    assert os.environ["HOME"] == str(Path.home())
    assert not (Path.home() / ".config" / "atrium" / "hosted.json").exists()
