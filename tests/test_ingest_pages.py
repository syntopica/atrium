"""Page refresh contracts on temporary instances with local remotes."""

import json
import subprocess
import unicodedata

import pytest
from fake_engine_python import fake_engine_python

from atrium.cli import main
from atrium.ingest.read_notes import read_notes
from atrium.sql.load_sql import load_sql
from atrium.store.open_store import open_store


def git(root, *args):
    subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "-c",
            "user.name=Example",
            "-c",
            "user.email=example@example.com",
            "-c",
            "commit.gpgsign=false",
            *args,
        ],
        capture_output=True,
        check=True,
        timeout=10,
    )


@pytest.fixture
def data(tmp_path, monkeypatch):
    folder = tmp_path / "instance"
    folder.mkdir()
    git(folder, "init", "-b", "main")
    monkeypatch.setenv("SYNTOPICA_DATA", str(folder))
    return folder


def configure(data, pages, mounts=()):
    config = {"brain": {"pages": pages, "shared": mounts, "sources": "pages/raw"}}
    (data / "syntopica.config.json").write_text(json.dumps(config))


def pages(data):
    connection = open_store(data / "atrium/index.sqlite3", read_only=True)
    try:
        return {
            (provider, name)
            for provider, _, name, _ in connection.execute(load_sql("sync/served_notes"))
        }
    finally:
        connection.close()


def test_shared_and_hub_readme_do_not_replace_one_another(data):
    configure(data, [".", "shared/team", "shared/team/categories"], ["shared/team"])
    team = data / "shared/team"
    (team / "categories").mkdir(parents=True)
    git(team, "init", "-b", "main")
    (team / "README.md").write_text("Shared team")
    (team / "categories/a.md").write_text("Category")
    (data / "README.md").write_text("Hub overview")
    (data / "pages/raw").mkdir(parents=True)
    (data / "pages/raw/ignored.md").write_text("Outside knowledge")
    (data / "escape.md").symlink_to(data / "pages/raw/ignored.md")
    (team / ".gitignore").write_text("scratch.md\n")
    (team / "scratch.md").write_text("Draft")
    for _ in range(2):
        assert main(["ingest-pages"]) == 0
        assert pages(data) == {
            ("brain", "README.md"),
            ("brain-team", "shared/team/README.md"),
            ("brain-team", "shared/team/categories/a.md"),
        }


def test_preview_is_read_only_and_large_shrinks_need_confirmation(data, capsys):
    configure(data, ["pages", "more"])
    for name in ("pages", "more"):
        (data / name).mkdir()
        (data / name / "one.md").write_text("Present")
    assert main(["ingest-pages", "--list", "--pull"]) == 0
    assert not (data / "atrium").exists()
    assert main(["ingest-pages"]) == 0
    stamp = data / "atrium/last-refresh"
    original = stamp.read_bytes()
    (data / "more").rename(data / "away")
    assert main(["ingest-pages", "--allow-shrink"]) == 1  # the group holds indexed pages
    assert len(pages(data)) == 2
    assert "directory missing" in capsys.readouterr().err
    (data / "syntopica.local.json").write_text('{"brain":{"pages":["pages"]}}')
    assert main(["ingest-pages", "--list"]) == 0
    assert "would remove: more/one.md" in capsys.readouterr().out
    assert main(["ingest-pages"]) == 1
    assert stamp.read_bytes() == original
    assert len(pages(data)) == 2
    assert main(["ingest-pages", "--allow-shrink"]) == 0
    assert pages(data) == {("brain", "pages/one.md")}


@pytest.mark.parametrize(
    "config",
    [
        {},
        {"pages": ["../outside"]},
        {"pages": ["pages/raw"], "sources": "pages/raw"},
        {"pages": "x"},
    ],
)
def test_bad_configuration_does_not_create_an_index(data, config):
    (data / "syntopica.config.json").write_text(json.dumps({"brain": config}))
    assert main(["ingest-pages"]) == 1
    assert not (data / "atrium/index.sqlite3").exists()


def test_shared_clone_fast_forwards_and_retains_local_pages_when_diverged(data, tmp_path, capsys):
    configure(data, ["shared/docs"], ["shared"])
    upstream = tmp_path / "upstream"
    (upstream / "docs").mkdir(parents=True)
    git(upstream, "init", "-b", "main")
    (upstream / "README.md").write_text("Not a page")
    (upstream / "docs/one.md").write_text("First")
    git(upstream, "add", ".")
    git(upstream, "commit", "-m", "First")
    git(data, "clone", str(upstream), "shared")
    (data / ".gitignore").write_text("shared/\n")
    (upstream / "docs/two.md").write_text("Second")
    git(upstream, "add", ".")
    git(upstream, "commit", "-m", "Second")
    assert main(["ingest-pages", "--list", "--pull"]) == 0
    assert not (data / "shared/docs/two.md").exists()
    assert main(["ingest-pages", "--pull"]) == 0
    assert pages(data) == {
        ("brain-shared", "shared/docs/one.md"),
        ("brain-shared", "shared/docs/two.md"),
    }
    for root in (upstream, data / "shared"):
        (root / "docs/one.md").write_text(root.name)
        git(root, "commit", "-am", "Diverge")
    assert main(["ingest-pages", "--pull"]) == 0
    assert "fast-forward refused" in capsys.readouterr().err
    assert (data / "shared/docs/one.md").read_text() == "shared"
    (data / "shared").rename(tmp_path / "missing")
    assert main(["ingest-pages", "--pull"]) == 1
    assert len(pages(data)) == 2


def test_decomposed_path_matches_composed_git_output(data, monkeypatch):
    name = "canción.md"
    (data / unicodedata.normalize("NFD", name)).write_text("Original")
    monkeypatch.setattr("atrium.ingest.read_notes.git_visible_paths", lambda _: {name})
    [note] = read_notes(data)
    assert note["path"] == name
    assert note["text"] == "Original"


def test_scheduled_refresh_uses_the_real_pages_command_with_stubbed_external_stages(data, tmp_path):
    import os
    import shutil
    import sys
    from pathlib import Path

    configure(data, ["configured"])
    (data / "configured").mkdir()
    (data / "configured/scheduled.md").write_text("Scheduled")
    script = tmp_path / "engine/bin/atrium-refresh"
    script.parent.mkdir(parents=True)
    shutil.copyfile(Path(__file__).parents[1] / "bin/atrium-refresh", script)
    fake_engine_python(tmp_path / "engine")
    cli = tmp_path / "engine/.venv/bin/atrium"
    cli.parent.mkdir(parents=True, exist_ok=True)
    cli.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = ingest-pages ]; then\n'
        '  [ "$2" = --pull ] || exit 40\n'
        '  exec "$TEST_PYTHON" -m atrium.cli "$@"\n'
        "fi\n"
    )
    cli.chmod(0o700)
    stub = tmp_path / "pnpm"
    stub.write_text("#!/bin/sh\nexit 0\n")
    stub.chmod(0o700)
    env = {
        **os.environ,
        "TEST_PYTHON": sys.executable,
        "PATH": f"{tmp_path}:/bin:/usr/bin",
        "SCRIBE_CHECKOUT": str(tmp_path),
        "MIN_INTERVAL": "0",
    }
    subprocess.run(["sh", str(script)], env=env, check=True, timeout=20)
    assert "stage ingest-pages" in (data / "atrium/refresh.log").read_text()
    assert pages(data) == {("brain", "configured/scheduled.md")}


def test_decomposed_tracked_name_uses_nfc_on_disk_and_in_the_index(data):
    configure(data, ["pages"])
    (data / "pages").mkdir()
    note = data / "pages" / unicodedata.normalize("NFD", "canción.md")
    note.write_text("Music")
    git(data, "add", ".")
    assert main(["ingest-pages"]) == 0
    assert pages(data) == {("brain", "pages/canción.md")}


def test_no_upstream_keeps_local_notes(data, capsys):
    configure(data, ["shared"], ["shared"])
    (data / "shared").mkdir()
    git(data / "shared", "init", "-b", "main")
    (data / "shared/local.md").write_text("Offline")
    assert main(["ingest-pages", "--pull"]) == 0
    assert "no upstream" in capsys.readouterr().err
    assert pages(data) == {("brain-shared", "shared/local.md")}


def test_a_skipped_group_fails_the_command_after_the_others_ran(data):
    configure(data, ["pages", "absent/docs"], ["absent"])
    (data / "pages").mkdir()
    (data / "pages/a.md").write_text("Here")

    assert main(["ingest-pages"]) == 1
    assert pages(data) == {("brain", "pages/a.md")}
    assert not (data / "atrium/last-refresh").exists()
