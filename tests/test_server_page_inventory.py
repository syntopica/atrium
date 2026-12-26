"""Omission from a page list is not proof of deletion."""

import hashlib

import pytest

from atrium.server.import_pages import import_pages
from atrium.server.list_pages import list_pages
from atrium.store.open_store import open_store
from atrium.sync.exported_page import ExportedPage


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    (tmp_path / "data").mkdir(mode=0o700)
    return tmp_path / "data"


def _page(provider, path):
    return ExportedPage(provider, "note", path, "0" * 64, "The kettle is blue.")


DIGEST = hashlib.sha256(b"note\0The kettle is blue.").hexdigest()


def _call(data, function, *args):
    connection = open_store(data / "index.sqlite3")
    try:
        return function(data, connection, *args)
    finally:
        connection.close()


def _files(data):
    return sorted(str(p.relative_to(data / "pages")) for p in (data / "pages").rglob("*.md"))


def _seed(data, docs=2):
    pages = [_page("brain", f"p{n:02}.md") for n in range(20)]
    pages += [_page("docs", f"d{n}.md") for n in range(docs)]
    _call(data, import_pages, pages)
    return {f"{p.provider}/{p.path}": DIGEST for p in pages}


def _without(listed, prefix):
    return {name: d for name, d in listed.items() if not name.startswith(prefix)}


@pytest.mark.parametrize("providers", [None, ["brain"]])
def test_a_provider_missing_from_the_list_is_held_not_removed(data, providers):
    listed = _without(_seed(data), "docs/")

    result = _call(data, list_pages, listed, False, providers)

    assert result == {"wanted": [], "removed": [], "held": 2}
    assert len(_files(data)) == 22


def test_confirmation_never_removes_a_provider_the_new_client_did_not_cover(data):
    listed = _without(_seed(data), "docs/")
    del listed["brain/p00.md"]

    result = _call(data, list_pages, listed, True, ["brain"])

    assert (result["removed"], result["held"]) == (["brain/p00.md"], 2)


def test_a_covered_provider_losing_over_a_tenth_needs_confirmation(data):
    listed = _seed(data)
    del listed["docs/d0.md"]

    assert _call(data, list_pages, listed, False, ["brain", "docs"]) == {"would_remove": 1}
    assert _call(data, list_pages, listed, True, ["brain", "docs"])["removed"] == ["docs/d0.md"]


def test_a_covered_empty_provider_is_removed_only_after_confirmation(data):
    listed = _without(_seed(data), "docs/")

    assert _call(data, list_pages, listed, False, ["brain", "docs"]) == {"would_remove": 2}
    result = _call(data, list_pages, listed, True, ["brain", "docs"])
    assert result["removed"] == ["docs/d0.md", "docs/d1.md"]


def test_an_old_client_confirmation_still_removes_what_it_omits(data):
    listed = _without(_seed(data), "docs/")

    assert _call(data, list_pages, listed, True, None)["removed"] == ["docs/d0.md", "docs/d1.md"]


def test_an_old_client_is_still_asked_about_a_large_omission(data):
    _seed(data)

    assert _call(data, list_pages, {}, False, None) == {"would_remove": 22}
    assert len(_files(data)) == 22
