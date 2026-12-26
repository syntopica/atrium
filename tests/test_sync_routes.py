"""The `/sync` addresses, over HTTP."""

import argparse
import hashlib
import json
import time
from dataclasses import asdict

import pytest
from server_memory import exported, found
from starlette.testclient import TestClient

from atrium.server.add_key import add_key
from atrium.server.build_app import build_app
from atrium.server.init_server import init_server
from atrium.server.server_settings import ServerSettings
from atrium.sync.record_digest import record_digest

SETTINGS = ServerSettings(
    server_id="0" * 32,
    url="https://memory.example.com",
    port=8765,
    socket=None,
    words_only=True,
)


@pytest.fixture(autouse=True)
def _state(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))


@pytest.fixture
def data(tmp_path):
    return tmp_path / "data"


@pytest.fixture
def keys(data):
    source = init_server(data, SETTINGS)
    return {
        "source": source,
        "other": add_key(data, "other", frozenset({"sync"})),
        "reader": add_key(data, "reader", frozenset({"read"})),
    }


@pytest.fixture
def client(data, keys):
    with TestClient(build_app(data, SETTINGS), base_url=SETTINGS.url) as opened:
        yield opened


@pytest.fixture
def call(client, keys):
    def run(method, path, key="source", **kwargs):
        headers = {"Authorization": f"Bearer {keys[key]}"}
        return client.request(method, path, headers=headers, **kwargs)

    return run


def _wait(condition):
    deadline = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < deadline, "the background work did not finish"
        time.sleep(0.02)


def test_the_state_says_whether_the_key_is_the_source(call):
    assert call("GET", "/sync/state").json() == {"server_id": "0" * 32, "source": True}
    assert call("GET", "/sync/state", "other").json()["source"] is False


def test_records_are_asked_for_sent_and_found(call, data):
    record = exported("conv")
    digests = {"digests": {record.job_key: record_digest(record)}}
    assert call("POST", "/sync/have", "other", json=digests).json() == {"wanted": [record.job_key]}

    for name in ("forget", "excluded"):
        assert (
            call("POST", "/sync/records", "other", json={"records": [asdict(record)]}).status_code
            == 409
        )
        assert call("PUT", f"/sync/files/{name}", content=b"").status_code == 204
    sent = call("POST", "/sync/records", "other", json={"records": [asdict(record), 5]})

    assert sent.json() == {"results": {record.job_key: "stored", "": "invalid"}}
    assert call("POST", "/sync/have", "other", json=digests).json() == {"wanted": []}
    assert len(found(data / "index.sqlite3", "conv")) == 1


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/sync/pages/list"),
        ("POST", "/sync/pages"),
        ("PUT", "/sync/files/forget"),
    ],
)
def test_only_the_source_sends_pages_and_files(call, data, method, path):
    body = {"pages": []} if "pages" in path else None

    assert call(method, path, "other", json=body).status_code == 403
    assert not (data / "forget").exists()


@pytest.mark.parametrize(
    ("method", "path"),
    [("POST", "/sync/have"), ("POST", "/sync/records"), ("PUT", "/sync/files/forget")],
)
def test_a_key_without_sync_gets_nothing(call, method, path):
    assert call(method, path, "reader", json={}).status_code == 403


def test_pages_are_listed_and_sent(call, data):
    text = "The kettle is blue."
    digest = hashlib.sha256(text.encode()).hexdigest()
    listed = {"pages": {"brain/a.md": digest}, "confirm_removal": False}
    assert call("POST", "/sync/pages/list", json=listed).json() == {
        "wanted": ["brain/a.md"],
        "removed": [],
    }
    page = {"provider": "brain", "role": "note", "path": "a.md", "sha256": "0", "text": text}
    bad = {**page, "path": "../b.md"}

    sent = call("POST", "/sync/pages", json={"pages": [page, bad, None]})

    assert sent.json() == {"stored": ["brain/a.md"]}
    assert len(found(data / "index.sqlite3", "kettle")) == 1
    refused = call("POST", "/sync/pages/list", json={"pages": {}, "confirm_removal": False})
    assert (refused.status_code, refused.json()) == (409, {"would_remove": 1})


def test_a_lone_surrogate_does_not_cost_the_answer(call):
    record = json.dumps(asdict(exported("conv"))).encode()
    body = b'{"records": [{"job_key": "\\ud800"}, ' + record + b"]}"

    response = call("POST", "/sync/records", content=body)

    assert response.status_code == 200
    assert response.json()["results"] == {"": "invalid", exported("conv").job_key: "stored"}


def test_a_lone_surrogate_in_a_page_list_is_not_wanted(call):
    body = b'{"pages": {"\\ud800/b.md": "0"}, "confirm_removal": false}'

    response = call("POST", "/sync/pages/list", content=body)

    assert (response.status_code, response.json()) == (200, {"wanted": [], "removed": []})


def test_a_forget_ledger_removes_records_in_the_background(call, data):
    record = exported("conv")
    call("POST", "/sync/records", json={"records": [asdict(record)]})
    from atrium.ingest.record_identity import record_identity

    line = f'{{"record_id": "{record_identity("synthesis/conv", "conv-ep-1")}", "event": "forget"}}'
    stored = data / "synthesis" / "records" / f"{record.job_key}.json"

    assert call("PUT", "/sync/files/forget", content=f"{line}\n").status_code == 204
    _wait(lambda: not stored.exists())
    assert call("PUT", "/sync/files/forget", content=b"").status_code == 409
    assert call("PUT", "/sync/files/keys", content=b"").status_code == 404
    assert call("PUT", "/sync/files/review", content=b"x\n").status_code == 400


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/sync/have", b"not json"),
        ("/sync/have", b"[]"),
        ("/sync/have", b'{"digests": []}'),
        ("/sync/have", b"[" * 100000),
        ("/sync/records", b'{"records": {}}'),
        ("/sync/pages/list", b'{"pages": {"a": 1}, "confirm_removal": false}'),
        ("/sync/pages/list", b'{"pages": {}, "confirm_removal": "yes"}'),
        ("/sync/pages", b"{}"),
    ],
)
def test_a_malformed_body_is_refused_without_detail(call, path, body):
    response = call("POST", path, content=body)

    assert (response.status_code, response.json()) == (400, {"error": "invalid request"})


def test_the_sizes_of_a_request_are_bounded(call):
    digests = {f"{number:032x}": "0" * 64 for number in range(5001)}

    assert call("POST", "/sync/have", json={"digests": digests}).status_code == 400
    assert call("POST", "/sync/records", json={"records": [None] * 201}).status_code == 400
    assert call("POST", "/sync/records", content=b" " * (5 * 2**20)).status_code == 413


def test_an_unexpected_failure_names_nothing(call, data):
    (data / "forget").mkdir()
    (data / "forget" / "ledger.jsonl").write_text("damaged\n{}\n")

    response = call("POST", "/sync/records", json={"records": [asdict(exported("conv"))]})

    assert (response.status_code, response.json()) == (500, {"error": "server error"})


def test_rebuild_runs_from_the_command_line(data, keys):
    from atrium.cli_parser.add_server_parser import add_server_parser
    from atrium.commands.run_server import run_server

    parser = argparse.ArgumentParser()
    add_server_parser(parser.add_subparsers())
    args = parser.parse_args(["server", "rebuild", "--data", str(data)])

    assert run_server(args) == 0
    assert (data / "index.sqlite3").exists()
