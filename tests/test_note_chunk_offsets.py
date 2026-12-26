"""Chunk labels and excerpt coordinates of one note stay where a citation left them."""

import hashlib

from atrium.context.render_evidence import render_evidence
from atrium.ingest.read_notes import read_notes
from atrium.ingest.to_note_records import to_note_records
from atrium.retrieve.hit import Hit

_PAGE = """---
title: A
type: topic
---

## Restore
```sh
# install
echo invoice --all
```
"""


def _records(text):
    note = {
        "path": "brain/notes/a.md",
        "text": text,
        "sha256": hashlib.sha256(text.encode()).hexdigest(),
    }
    return list(to_note_records(note))


def _evidence(record, query, budget):
    hit = Hit(
        record.record_id,
        record.text,
        1.0,
        "words",
        record.conversation_id,
        record.source_sha256,
        None,
        record.provider,
        record.role,
    )
    return render_evidence(hit, query, budget, "curated", None)


def test_the_worked_example_keeps_its_chunk_and_coordinates():
    records = _records(_PAGE)
    # Atrium's splitter does start a section at `# install` inside the fence.
    # Brain's reader does not; moving Atrium to that rule would renumber chunks.
    assert [record.event_id for record in records] == ["chunk-0000", "chunk-0001", "chunk-0002"]
    assert records[1].text == "## Restore\n```sh"
    chunk = records[2]
    start = chunk.text.index("invoice")
    assert (start, start + len("invoice")) == (15, 22)
    item = _evidence(chunk, "invoice", 20)
    assert (item["excerpt_start"], item["excerpt_end"], item["excerpt_focus"]) == (8, 28, 10)
    assert item["text"] == chunk.text[8:28]
    assert item["text"][7:14] == "invoice"
    assert item["note_path"] == "brain/notes/a.md"
    assert (item["trust"], item["excerpt_basis"]) == ("curated", "redacted_text")


def test_offsets_count_characters_after_bom_crlf_accents_and_emoji(tmp_path):
    raw = ("\ufeff# Cafe\u0301 🧾\r\n\r\n" + "relleno 🧾 " * 40 + "invoice fin\r\n").encode()
    (tmp_path / "note.md").write_bytes(raw)
    (note,) = read_notes(tmp_path)
    assert note["sha256"] == hashlib.sha256(raw).hexdigest()
    (record,) = list(to_note_records(note))
    assert record.text.startswith("\ufeff# Cafe\u0301")
    assert "\r\n\r\n" in record.text
    item = _evidence(record, "invoice", 30)
    assert item["text"] == record.text[item["excerpt_start"] : item["excerpt_end"]]
    at = record.text.index("invoice") - item["excerpt_start"]
    assert item["text"][at : at + 7] == "invoice"
    assert item["excerpt_focus"] == at + 3


def test_offsets_are_measured_on_the_redacted_chunk():
    (record,) = _records("password: SyntheticOnly123\n" + "word " * 60 + "invoice")
    assert "SyntheticOnly123" not in record.text
    item = _evidence(record, "invoice", 30)
    assert item["text"] == record.text[item["excerpt_start"] : item["excerpt_end"]]
    assert "invoice" in item["text"]


def test_a_longer_word_is_kept_but_does_not_take_the_focus():
    (record,) = _records("lorem " * 60 + "invoices")
    item = _evidence(record, "invoice", 40)
    assert (item["excerpt_start"], item["excerpt_focus"]) == (0, 0)
    assert item["record_id"] == record.record_id


def test_repeated_and_empty_source_slots_stay_as_written():
    page = "---\nsources:\n  - one\n  -\n  - three\n  - three\n---\n\nClaim [S2].\n"
    (record,) = _records(page)
    assert record.text == page.strip()
