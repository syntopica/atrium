"""Register the local reviewed command."""

from pathlib import Path

from atrium.cli_parser.sub_parsers import SubParsers


def add_reviewed_parser(subcommands: SubParsers) -> None:
    """Require explicit selectors for reviewed."""
    review = subcommands.add_parser("reviewed", help="Read a reviewed project topic locally")
    review.add_argument("kind", choices=("preference", "procedure"))
    review.add_argument("topic")
    review.add_argument("--project", type=Path, required=True)
    review.add_argument("--note", required=True, help="Indexed Brain review note path")
    review.add_argument("--revision", help="Require the exact review revision from discovery")
