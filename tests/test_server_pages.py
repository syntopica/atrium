"""The curated pages the source sends."""

import hashlib

import pytest
from initialize_server_data import initialize_server_data
from server_memory import found, rows

from atrium.server.import_pages import import_pages
from atrium.server.list_pages import list_pages
from atrium.server.rebuild_index import rebuild_index
from atrium.server.valid_page_path import valid_page_path
from atrium.store.open_store import open_store
from atrium.sync.exported_page import ExportedPage


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path / "state"))
    (tmp_path / "data").mkdir(mode=0o700)
    return tmp_path / "data"


def _page(path, text="The kettle is blue.", provider="brain", role="note"):
    return ExportedPage(provider, role, path, "0" * 64, text)


def _digest(text="The kettle is blue."):
    return hashlib.sha256(b"note\0" + text.encode()).hexdigest()


def _call(data, function, *args):
    connection = open_store(data / "index.sqlite3")
    try:
        return function(data, connection, *args)
    finally:
        connection.close()


def _files(data):
    return sorted(str(path.relative_to(data)) for path in (data / "pages").rglob("*.md"))


@pytest.mark.parametrize(
    "path",
    [
        "../x.md",
        "/x.md",
        "a/../../x.md",
        "x.txt",
        ".git/x.md",
        "",
        "a//x.md",
        "a/./x.md",
        "a\\x.md",
        "x\0.md",
        "node_modules/x.md",
        "a.md/x.md",
        "a" * 300 + ".md",
        "a/" * 600 + "x.md",
        "\ud800.md",
        None,
    ],
)
def test_a_page_path_outside_its_folder_is_refused(data, path):
    _call(data, import_pages, [_page(path), _page("good.md")])

    assert not valid_page_path(path)
    assert _files(data) == ["pages/brain/note/good.md"]
    assert not (data.parent / "x.md").exists()


@pytest.mark.parametrize(
    "page",
    [
        _page("x.md", provider="../up"),
        _page("x.md", provider=".."),
        _page("x.md", provider="synthesis"),
        _page("x.md", role="user"),
        _page("x.md", text=None),
        _page("x.md", text="lone \ud800"),
    ],
)
def test_a_page_with_a_bad_provider_role_or_text_is_refused(data, page):
    _call(data, import_pages, [page])

    assert not (data / "pages").exists()


def test_a_symlinked_provider_folder_leads_no_write_outside(data, tmp_path):
    (tmp_path / "outside").mkdir()
    (data / "pages").mkdir()
    (data / "pages" / "brain").symlink_to(tmp_path / "outside")

    with pytest.raises(OSError, match="outside"):
        _call(data, import_pages, [_page("x.md")])

    assert list((tmp_path / "outside").iterdir()) == []


def test_the_role_of_a_page_survives_a_rebuild_and_follows_a_change(data):
    initialize_server_data(data)
    _call(data, import_pages, [_page("web.md", role="source")])
    (data / "index.sqlite3").unlink()
    rebuild_index(data)
    assert [row[0] for row in rows(data / "index.sqlite3")] == ["source"]

    _call(data, import_pages, [_page("web.md", role="note")])

    assert [row[0] for row in rows(data / "index.sqlite3")] == ["note"]
    assert _files(data) == ["pages/brain/note/web.md"]


def test_the_list_asks_for_the_missing_and_the_changed_pages(data):
    _call(data, import_pages, [_page("same.md"), _page("old.md")])
    listed = {
        "brain/same.md": _digest(),
        "brain/old.md": _digest("new text"),
        "brain/new.md": _digest(),
        "brain/../bad.md": _digest(),
    }

    result = _call(data, list_pages, listed, False)

    assert result == {"wanted": ["brain/old.md", "brain/new.md"], "removed": []}


@pytest.mark.parametrize("name", ["synthesis/x.md", "../x.md", "\ud800/b.md", "a b/x.md", "x.md"])
def test_a_page_of_a_provider_that_is_never_stored_is_not_asked_for(data, name):
    assert _call(data, list_pages, {name: _digest()}, False) == {"wanted": [], "removed": []}


def test_a_list_that_removes_more_than_a_tenth_changes_nothing(data):
    pages = [_page(f"p{number:02}.md", f"page number {number}") for number in range(20)]
    _call(data, import_pages, pages)
    listed = {f"brain/{p.path}": _digest(p.text) for p in pages[:17]}

    assert _call(data, list_pages, listed, False) == {"would_remove": 3}
    assert len(_files(data)) == 20

    result = _call(data, list_pages, listed, True)

    assert result["removed"] == ["brain/p17.md", "brain/p18.md", "brain/p19.md"]
    assert len(_files(data)) == 17
    assert found(data / "index.sqlite3", "number 18") == []
    assert len(rows(data / "index.sqlite3")) == 17


def test_a_tenth_of_the_pages_goes_without_confirmation(data):
    pages = [_page(f"p{number:02}.md") for number in range(20)]
    _call(data, import_pages, pages)

    result = _call(data, list_pages, {f"brain/{p.path}": _digest() for p in pages[:18]}, False)

    assert len(result["removed"]) == 2


def test_removing_one_provider_keeps_the_same_path_of_another(data):
    _call(data, import_pages, [_page("a.md", "from brain"), _page("a.md", "from docs", "docs")])

    _call(data, list_pages, {"brain/a.md": _digest("from brain")}, True)

    assert [row[1] for row in rows(data / "index.sqlite3")] == ["from brain"]
