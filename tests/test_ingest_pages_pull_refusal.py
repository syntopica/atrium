"""A refused fast-forward stays visible until a later pull succeeds."""

import json
import subprocess

from atrium.cli import main


def _git(root, *args):
    identity = ["user.name=Example", "user.email=example@example.com", "commit.gpgsign=false"]
    flags = [part for setting in identity for part in ("-c", setting)]
    command = ["git", "-C", str(root), *flags, *args]
    subprocess.run(command, capture_output=True, check=True, timeout=10)


def _diverged_instance(tmp_path, monkeypatch):
    data, upstream = tmp_path / "instance", tmp_path / "upstream"
    data.mkdir()
    (upstream / "docs").mkdir(parents=True)
    _git(upstream, "init", "-b", "main")
    (upstream / "docs/one.md").write_text("First")
    _git(upstream, "add", ".")
    _git(upstream, "commit", "-m", "First")
    _git(data, "init", "-b", "main")
    _git(data, "clone", str(upstream), "shared")
    (data / ".gitignore").write_text("shared/\n")
    config = {"brain": {"pages": ["shared/docs"], "shared": ["shared"], "sources": "raw"}}
    (data / "syntopica.config.json").write_text(json.dumps(config))
    for root in (upstream, data / "shared"):
        (root / "docs/one.md").write_text(root.name)
        _git(root, "commit", "-am", "Diverge")
    monkeypatch.setenv("SYNTOPICA_DATA", str(data))
    return data


def _status(capsys):
    capsys.readouterr()
    assert main(["status", "--json"]) == 0
    return json.loads(capsys.readouterr().out)["refusedPulls"]


def _doctor(capsys):
    capsys.readouterr()
    main(["doctor", "--json"])
    checks = json.loads(capsys.readouterr().out)["checks"]
    return next(check for check in checks if check["name"] == "pages-pull")


def test_a_refused_pull_is_reported_and_cleared_by_the_next_good_one(tmp_path, monkeypatch, capsys):
    data = _diverged_instance(tmp_path, monkeypatch)
    refused = {"brain-shared": "fast-forward refused"}

    assert main(["ingest-pages", "--pull"]) == 0
    assert _status(capsys) == refused
    assert _doctor(capsys)["code"] == "pages_pull_refused"
    assert main(["status"]) == 0
    assert "brain-shared (fast-forward refused)  <- STALE" in capsys.readouterr().out

    # Neither a run without a pull, a preview, nor an absent mount proves the pages current.
    assert main(["ingest-pages"]) == 0
    assert main(["ingest-pages", "--list", "--pull"]) == 0
    (data / "shared").rename(tmp_path / "away")
    assert main(["ingest-pages", "--pull"]) == 1
    assert _status(capsys) == refused
    (tmp_path / "away").rename(data / "shared")

    _git(data / "shared", "reset", "--hard", "@{upstream}")
    assert main(["ingest-pages", "--pull"]) == 0
    assert _status(capsys) == {}
    assert _doctor(capsys)["code"] == "pages_pull_current"


def test_a_mount_removed_from_the_configuration_drops_its_refusal(tmp_path, monkeypatch, capsys):
    data = _diverged_instance(tmp_path, monkeypatch)
    assert main(["ingest-pages", "--pull"]) == 0
    (data / "local.md").write_text("Local")
    config = {"brain": {"pages": ["."], "sources": "raw"}}
    (data / "syntopica.config.json").write_text(json.dumps(config))

    assert main(["ingest-pages", "--pull"]) == 0
    assert _status(capsys) == {}


def test_a_damaged_record_is_not_read_as_current(tmp_path, monkeypatch, capsys):
    data = _diverged_instance(tmp_path, monkeypatch)
    assert main(["ingest-pages", "--pull"]) == 0
    (data / "atrium/pull-refusals.json").write_text("{")

    assert _doctor(capsys)["code"] == "pages_pull_refused"
