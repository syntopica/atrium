"""Register the local reviewed command."""

from pathlib import Path

from atrium.cli_parser.sub_parsers import SubParsers


def add_reviewed_parser(subcommands: SubParsers) -> None:
    """Require explicit selectors for reviewed."""
    review = subcommands.add_parser(
        "reviewed",
        help="Read a reviewed project topic locally",
        description="Read one reviewed topic from the local index. Copy the exact kind, "
        "topic and note from topics. Pin --revision to review_revision to reject changes. "
        "A null review means no unique eligible entry was selected.",
    )
    review.add_argument(
        "kind", choices=("preference", "procedure"), help="Type of reviewed statement"
    )
    review.add_argument("topic", help="Exact topic returned by topics or mistakes")
    review.add_argument(
        "--project",
        type=Path,
        required=True,
        help="Directory inside the project to use for this request",
    )
    review.add_argument("--note", required=True, help="Indexed Brain review note path")
    review.add_argument("--revision", help="Require the exact review revision from discovery")
