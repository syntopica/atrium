"""Exercise query handling for local Markdown links."""

from atrium.context.link_occurrences import link_occurrences


def test_query_is_not_part_of_the_indexed_path():
    link = "[setup](../guide.md?ref=course#steps)"
    assert link_occurrences(link, "docs/page.md") == [(0, len(link), ("guide.md",))]
    assert link_occurrences("[here](?ref=course)", "docs/page.md") == []
    for target in ("https://example.org/a.md", "/a.md", "../../a.md", "%2Fetc/a.md"):
        assert not link_occurrences(f"[x]({target}?ref=course)", "docs/page.md")[0][2]
    for literal in ("[file](a%3Fb.md)", "[[a?b.md]]"):
        assert link_occurrences(literal, "page.md")[0][2] == ("a?b.md",)
