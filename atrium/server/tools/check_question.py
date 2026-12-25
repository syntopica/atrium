"""Refuse a question no model should be given."""

from mcp.server.mcpserver.exceptions import ToolError


def check_question(query: str) -> None:
    """Accept a query that has words and at most 4000 characters.

    Raises:
        ToolError: ``query`` is blank or longer.
    """
    if not query.strip() or len(query) > 4000:  # noqa: PLR2004 -- the models read far less
        raise ToolError("query must not be blank and may have at most 4000 characters")
