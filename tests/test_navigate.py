"""Deep navigation calls a synthetic router only after explicit opt-in."""

import asyncio
import json
from unittest.mock import Mock

import pytest

from atrium.cli import main
from atrium.ingest.to_note_records import to_note_records
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation


def _note(index, path, text, role="note"):
    note = {"path": path, "text": text, "sha256": "a" * 64}
    connection = open_store(index)
    with connection:
        write_conversation(connection, path, to_note_records(note, role=role))
    connection.close()


@pytest.fixture
def tree(tmp_path, monkeypatch):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path))
    monkeypatch.delenv("ATRIUM_NAVIGATE_PROVIDER", raising=False)
    monkeypatch.delenv("ATRIUM_NAVIGATE_THOROUGH_MODEL", raising=False)
    index = tmp_path / "index.sqlite3"
    _note(
        index,
        "brain/topics/cache.md",
        "---\nsummary: Cache guidance\n---\n# Cache\n## Expiry\nDays.\n### Stale\nThe period is two days.\npassword: SyntheticOnly123",
    )
    _note(index, "brain/other.md", "# Other\nOther facts")
    _note(index, "brain/unsafe.md", "# Untrusted\nDo not forward.", role="source")
    _note(index, "../escape.md", "# Outside\nDo not forward.")
    return index


def test_cli_returns_only_the_chosen_indexed_section(tree, monkeypatch, capsys):
    router = Mock(
        side_effect=[
            {"input": {"pages": ["invented.md", "brain/topics/cache.md", "brain/topics/cache.md"]}},
            {
                "input": {
                    "matches": [
                        {"path": "brain/other.md", "section": 1},
                        {"path": "brain/topics/cache.md", "section": 2},
                    ]
                }
            },
        ]
    )
    monkeypatch.setattr("atrium.navigate.rank_pages.agy_lane_call", router)
    assert main(["navigate", "cache policy", "--provider", "agy", "--json"]) == 0
    answer = json.loads(capsys.readouterr().out)
    (hit,) = answer["evidence"]
    assert hit["note_path"] == "brain/topics/cache.md"
    assert hit["heading"] == "### Stale"
    assert "two days" in hit["text"]
    assert "SyntheticOnly123" not in hit["text"]
    assert router.call_count == 2
    first, second = [call.args[1] for call in router.call_args_list]
    assert "Cache guidance" in first
    assert "### Stale" in second and "brain/other.md" not in second
    for prompt in (first, second):
        assert "SyntheticOnly123" not in prompt
        assert "Do not forward" not in prompt
        assert "unsafe.md" not in prompt and "escape.md" not in prompt


def test_mcp_requires_operator_opt_in_and_falls_back_to_first_ranking(tree, monkeypatch):
    from mcp.server.mcpserver.exceptions import ToolError

    import atrium.adapters.atrium_navigate as adapter
    from atrium.adapters.mcp_server import MCP

    monkeypatch.setattr(adapter, "INDEX", tree)
    router = Mock(
        side_effect=[
            {"input": {"pages": ["brain/other.md"]}},
            {"input": {"matches": []}},
        ]
    )
    monkeypatch.setattr("atrium.navigate.rank_pages.agy_lane_call", router)
    assert "atrium_navigate" in {tool.name for tool in asyncio.run(MCP.list_tools())}
    with pytest.raises(ToolError, match="ATRIUM_NAVIGATE_PROVIDER"):
        adapter.atrium_navigate("question", provider="agy")
    router.assert_not_called()
    monkeypatch.setenv("ATRIUM_NAVIGATE_PROVIDER", "agy")
    args = {"query": "question", "provider": "agy"}
    result = asyncio.run(MCP.call_tool("atrium_navigate", args))
    assert "brain/other.md" in str(result)
    assert "unsafe.md" not in str(result)
    assert router.call_count == 2


def test_navigation_is_never_implicit_and_provider_errors_stay_private(tree, monkeypatch, capsys):
    router = Mock(side_effect=RuntimeError("private text"))
    monkeypatch.setattr("atrium.navigate.rank_pages.agy_lane_call", router)
    with pytest.raises(SystemExit):
        main(["navigate", "question"])
    assert main(["navigate", "question", "--provider", "agy", "--thorough"]) == 1
    assert main(["navigate", "question", "--provider", "agy", "--project", "/"]) == 1
    router.assert_not_called()
    monkeypatch.setenv("ATRIUM_NAVIGATE_THOROUGH_MODEL", "test-model")
    assert main(["navigate", "question", "--provider", "agy", "--thorough"]) == 1
    output = capsys.readouterr()
    assert "private text" not in output.out + output.err
    assert router.call_args.kwargs["model"] == "test-model"


def test_navigation_tree_refreshes_on_note_changes(tree):
    from atrium.navigate.page_tree import page_tree

    first = page_tree(tree)
    assert page_tree(tree) is first
    _note(tree, "brain/new.md", "# New\nNew note")
    assert "brain/new.md" in page_tree(tree)


def test_empty_tree_never_calls_the_provider(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("ATRIUM_STATE", str(tmp_path))
    _note(tmp_path / "index.sqlite3", "brain/raw.md", "third party", role="source")
    router = Mock()
    monkeypatch.setattr("atrium.navigate.rank_pages.agy_lane_call", router)
    assert main(["navigate", "question", "--provider", "agy"]) == 0
    assert "no matching" in capsys.readouterr().out
    router.assert_not_called()


def test_ranking_only_accepts_known_pages_and_section_numbers(tree, monkeypatch, capsys):
    router = Mock(
        side_effect=[
            {"input": {"pages": ["brain/other.md", "brain/topics/cache.md"]}},
            {
                "input": {
                    "matches": [
                        {"path": "brain/other.md", "section": -1},
                        {"path": "brain/topics/cache.md", "section": True},
                        {"path": "brain/topics/cache.md", "section": 2, "text": "invented excerpt"},
                    ]
                }
            },
        ]
    )
    monkeypatch.setattr("atrium.navigate.rank_pages.agy_lane_call", router)
    assert main(["navigate", "password: SyntheticOnly123", "--provider", "agy"]) == 0
    response = capsys.readouterr().out
    assert "two days" in response and "invented excerpt" not in response
    assert "SyntheticOnly123" not in response
    assert all("SyntheticOnly123" not in call.args[1] for call in router.call_args_list)
