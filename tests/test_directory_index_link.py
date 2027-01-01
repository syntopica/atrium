"""Verify that slash links target the index in the named directory."""

from atrium.context.link_targets import link_targets


def test_markdown_directory_index():
    origin = "docs/topic/note.md"
    assert link_targets("[guide](../guide/?lang=en#setup)", origin) == [
        ("docs/guide/index.md", "guide/index.md")
    ]
    assert link_targets("[guide](./)", origin)[0][0] == "docs/topic/index.md"
    assert link_targets("[guide](guide)", origin)[0][0] == "docs/topic/guide.md"
    assert link_targets("[guide](../../../outside/)", origin) == [()]
    assert link_targets("[guide](https://example.org/)", origin) == [()]
