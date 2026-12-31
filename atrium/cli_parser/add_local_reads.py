"""Register opt-in local memory commands."""

from pathlib import Path

from atrium.cli_parser.sub_parsers import SubParsers


def add_local_reads(subcommands: SubParsers) -> None:
    """Require explicit selectors for both local readers."""
    review = subcommands.add_parser("reviewed", help="Read a reviewed project topic locally")
    review.add_argument("kind", choices=("preference", "procedure"))
    review.add_argument("topic")
    review.add_argument("--project", type=Path, required=True)
    review.add_argument("--note", required=True, help="Indexed Brain review note path")
    follow = subcommands.add_parser("follow", help="List or read direct local note links")
    follow.add_argument("parent")
    follow.add_argument("revision")
    follow.add_argument("--target", nargs=2, metavar=("RECORD_ID", "REVISION"))
