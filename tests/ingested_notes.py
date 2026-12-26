"""A note folder and the index built from it."""

from atrium.commands.run_ingest_notes import run_ingest_notes


def ingested_notes(state, tmp_path, pages):
    root = tmp_path / "notes"
    for path, text in pages.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    index = state / "index.sqlite3"
    run_ingest_notes(index, root, "brain", ())
    return index, root
