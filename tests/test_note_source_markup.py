"""Markup a reader could interpret differently: retirement blocks, fences, basenames."""

import pytest

from atrium.context.link_targets import link_targets
from atrium.context.linked_hits import linked_hits
from atrium.context.parse_retirement import parse_retirement
from atrium.context.retirement import Retirement
from atrium.ingest.to_note_records import to_note_records
from atrium.retrieve.hit import Hit
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation

_RETIRED = (
    "---\ntitle: Old\nretired:\n  since: 2026-09-22\n  replaced_by: New\n  terms: [Old]\n---\n"
    "\n# Old\n\nGone.\n"
)


@pytest.mark.parametrize(
    "text",
    [_RETIRED, "\ufeff" + _RETIRED, _RETIRED.replace("\n", "\r\n")],
    ids=["lf", "bom", "crlf"],
)
def test_a_framed_retirement_block_is_read_from_the_stored_chunk(text):
    first = next(iter(to_note_records({"path": "n.md", "text": text, "sha256": "s"})))
    assert parse_retirement(first.text, "n.md") == Retirement(("Old",), "2026-09-22", "New", "n.md")


@pytest.mark.parametrize(
    "text",
    [
        "```\n[[notes/b]]\n```",
        "~~~md\n[x](b.md)\n~~~",
        "  ````\r\n```\r\n[[notes/b]]\r\n````\r\n",
    ],
    ids=["backticks", "tildes", "crlf-nested"],
)
def test_a_fenced_link_is_not_a_link(text):
    assert link_targets(text, "notes/a.md") == []
    assert len(link_targets(f"{text}\n[[c]]", "notes/a.md")) == 1


def test_a_shared_basename_resolves_by_folder_or_not_at_all(tmp_path):
    connection = open_store(tmp_path / "index.sqlite3")
    with connection:
        for path in ("x/b.md", "y/b.md"):
            note = {"path": path, "text": f"# B\n\npage {path}", "sha256": path}
            write_conversation(connection, path, to_note_records(note))

    def follow(origin):
        root = Hit("root", "See [[b]].", 1.0, "words", origin, "s", None, "brain", "note")
        found, warnings = linked_hits(connection, [root], 5)
        return [(hit.conversation_id, hit.lane, parent) for hit, parent in found], warnings

    assert follow("x/a.md") == ([("x/b.md", "linked", "root")], [])
    assert follow("z/a.md") == ([], ["unresolved_indexed_link"])
    connection.close()
