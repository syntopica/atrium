"""The visible paths come from the notes tree, whatever repository a hook runs in."""

import subprocess

from atrium.ingest.git_visible_paths import git_visible_paths


def test_an_inherited_git_directory_does_not_answer_for_the_notes_tree(tmp_path, monkeypatch):
    notes, other = tmp_path / "notes", tmp_path / "other"
    for root in (notes, other):
        subprocess.run(["git", "init", "-q", str(root)], check=True, timeout=10)
    (notes / "scratch.md").write_text("generated")
    (notes / "page.md").write_text("curated")
    (notes / "kept.md").write_text("tracked although ignored")
    (notes / ".gitignore").write_text("scratch.md\nkept.md\n")
    subprocess.run(["git", "-C", str(notes), "add", "-f", "kept.md"], check=True, timeout=10)
    monkeypatch.setenv("GIT_DIR", str(other / ".git"))
    assert git_visible_paths(notes) == {".gitignore", "page.md", "kept.md"}
