"""Hosted judgments over an authorized context receipt."""

from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from atrium.feedback.feedback_directory import feedback_directory
from atrium.server.feedback.hosted_judgment import hosted_judgment
from atrium.server.feedback.publish_judgment import publish_judgment
from atrium.server.feedback.receipts import Receipts
from atrium.server.tools.calling_key import calling_key
from atrium.server.tools.refuse_unknown_arguments import refuse_unknown_arguments
from atrium.server.tools.tool_failure import tool_failure


def hosted_feedback(app: MCPServer, data: Path, configured: str, receipts: Receipts) -> None:
    """Register only on explicitly configured applications."""

    @app.tool(
        name="feedback",
        annotations=ToolAnnotations(
            read_only_hint=False, destructive_hint=False, idempotent_hint=True
        ),
    )
    def run(ctx: Context, request_id: str, items: list[dict[str, str]]) -> dict[str, list[str]]:
        """At task end rate 1 to 20 observed outcomes from context. Skip uncertain or unused results.

        Use rating helpful, irrelevant or outdated with record_id. For preferred include
        record_id and over_record_id. For missing omit record_id and optionally provide
        both found_record_id and found_source_sha256 as an unverified independent discovery.
        """
        key = calling_key(ctx, "read")
        calling_key(ctx, "feedback")
        refuse_unknown_arguments(ctx, "feedback", {"request_id", "items"})
        if not 1 <= len(items) <= 20:  # noqa: PLR2004 -- protocol limit
            raise ToolError("Expected 1 to 20 judgments")
        try:
            request = receipts.lookup(key, request_id)
            events = [hosted_judgment(request, item) for item in items]
        except ValueError:
            raise ToolError("Invalid or expired feedback request or target") from None
        try:
            directory = feedback_directory(configured, data)
            return {"statuses": [publish_judgment(directory, event) for event in events]}
        except (OSError, ValueError, RuntimeError) as error:
            raise tool_failure(ctx, "Feedback destination unavailable", error) from None
