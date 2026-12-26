"""A host report needs no real questions or writes to the server."""

import json

from atrium.cli import main
from atrium.server.init_server import init_server
from atrium.server.note_hosted import note_hosted
from atrium.server.read_keys import read_keys
from atrium.server.receipts import Receipts
from atrium.server.server_settings import ServerSettings


def test_check_is_read_only_and_counts_unacknowledged(tmp_path, capsys):
    data = tmp_path / "server"
    settings = ServerSettings("a" * 32, "https://memory.example.org", 8765, None, words_only=True)
    init_server(data, settings)
    key = next(iter(read_keys(data).values()))
    note_hosted(data, [str(i) * 32 for i in range(3)])
    Receipts(data).received(key.key_id, 1)

    def snapshot():
        return {p: (p.stat().st_size, p.stat().st_mtime_ns) for p in data.rglob("*")}

    before = snapshot()
    assert main(["server", "check", "--data", str(data), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["last_sync"]
    assert report["unacknowledged"] == 2
    assert report["trigram"]
    assert snapshot() == before


def test_capacity_uses_warm_cost(monkeypatch):
    from atrium.server.measure_reranking import measure_reranking

    monkeypatch.setattr("atrium.server.measure_reranking.CrossEncoder.score", lambda *_: [1.0])
    clock = iter([10.0, 11.0])
    monkeypatch.setattr("atrium.server.measure_reranking.monotonic", lambda: next(clock))
    assert measure_reranking() == 30


def test_check_reports_missing_resources(tmp_path, monkeypatch):
    from atrium.server.check_host import check_host

    tmp_path.chmod(0o755)
    monkeypatch.setattr("atrium.server.check_host.model_is_cached", lambda: False)
    monkeypatch.setattr("atrium.server.check_host.memory_limit", lambda: 1)
    monkeypatch.setattr("atrium.server.check_host.supports_trigram", lambda: False)
    warnings = " ".join(check_host(tmp_path)["warnings"])
    for text in ("chmod 700", "trigram", "--words-only", "memory", "model"):
        assert text in warnings
