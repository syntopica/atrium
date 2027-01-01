"""Register the local follow command."""

from atrium.cli_parser.sub_parsers import SubParsers


def add_follow_parser(subcommands: SubParsers) -> None:
    """Require explicit selectors for follow."""
    follow = subcommands.add_parser(
        "follow",
        help="List local note links or verify a revision-pinned path",
        description="List links from a local note. Markdown queries and fragments are ignored "
        "for lookup. A trailing slash selects index.md. Copy IDs and revisions from the menu. "
        "Repeat --via for intermediate selections with their original page numbers. "
        "Use --page for the final menu and --target to read a destination.",
    )
    follow.add_argument("parent", help="Starting note record ID from retrieved evidence")
    follow.add_argument("revision", help="Exact source revision of the starting note")
    follow.add_argument(
        "--page",
        type=int,
        default=1,
        choices=range(1, 11),
        help="Page of outgoing links to inspect (default: 1)",
    )
    follow.add_argument(
        "--target",
        nargs=2,
        metavar=("RECORD_ID", "REVISION"),
        help="Read this entry from the selected page instead of listing links",
    )
    follow.add_argument(
        "--via",
        nargs=3,
        action="append",
        default=[],
        metavar=("RECORD_ID", "REVISION", "PAGE"),
        help="Verify an intermediate menu selection, up to three in order",
    )
