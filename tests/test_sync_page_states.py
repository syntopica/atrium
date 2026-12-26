"""What the client lists: unreadable, withheld and unmapped pages are not deletions."""

from atrium_state_fixture import atrium_state_fixture  # noqa: F401
from ingested_notes import ingested_notes as _notes
from long_summary import LONG

from atrium.store.open_store import open_store
from atrium.sync.read_pages import read_pages


def _listed(index, roots, held_back, previous):
    connection = open_store(index)
    try:
        return read_pages(connection, roots, held_back, previous)
    finally:
        connection.close()


def test_a_held_back_page_already_sent_stays_listed_without_a_body(state, tmp_path):
    index, root = _notes(state, tmp_path, {"a.md": LONG, "b.md": LONG, "c.md": LONG})
    previous = {"brain/a.md": "1" * 64}
    held_back = frozenset({"brain/a.md", "brain/c.md"})

    listed, pages = _listed(index, {"brain": root}, held_back, previous)

    assert listed["brain/a.md"] == "1" * 64
    assert "brain/c.md" not in listed  # never sent: its name stays here
    assert list(pages) == ["brain/b.md"]


def test_the_pages_of_an_unmapped_provider_stay_listed(state, tmp_path):
    index, root = _notes(state, tmp_path, {"a.md": LONG})
    previous = {"docs/x.md": "2" * 64, "brain/gone.md": "3" * 64}

    listed, _pages = _listed(index, {"brain": root}, frozenset(), previous)

    assert listed["docs/x.md"] == "2" * 64
    assert "brain/gone.md" not in listed
