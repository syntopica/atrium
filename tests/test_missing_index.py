"""A computer that keeps no index is told so, not shown a traceback."""

import json

from atrium.cli import main


def test_status_says_so_in_one_line(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path))
    assert main(["status"]) == 1
    printed = capsys.readouterr()
    assert printed.out == ""
    assert printed.err.startswith("no index at ")


def test_doctor_reports_it_as_broken(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path))
    assert main(["doctor", "--json"]) == 1
    last = json.loads(capsys.readouterr().out)["checks"][-1]
    assert (last["name"], last["code"], last["ok"]) == ("index", "index_missing", False)
