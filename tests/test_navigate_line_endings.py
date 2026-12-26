"""A byte order mark or CRLF endings do not turn frontmatter into page text."""

import pytest

from atrium.navigate.navigation_page import navigation_page

_PAGE = "---\ntitle: Cache\nsummary: Guidance\n---\n# Cache\n\n## Expiry\nDays.\n"


@pytest.mark.parametrize(
    "body",
    [_PAGE, "\ufeff" + _PAGE, _PAGE.replace("\n", "\r\n")],
    ids=["lf", "bom", "crlf"],
)
def test_frontmatter_is_metadata_whatever_the_line_endings(body):
    page = navigation_page("fallback", body, "digest")
    assert (page["title"], page["summary"]) == ("Cache", "Guidance")
    assert page["sections"] == [{"heading": "## Expiry", "text": "## Expiry\nDays."}]
