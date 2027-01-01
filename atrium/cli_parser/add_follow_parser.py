"""Register the local follow command."""

from atrium.cli_parser.sub_parsers import SubParsers


def add_follow_parser(subcommands: SubParsers) -> None:
    """Require explicit selectors for follow."""
    follow = subcommands.add_parser("follow", help="List or read direct local note links")
    follow.add_argument("parent")
    follow.add_argument("revision")
    follow.add_argument("--page", type=int, default=1, choices=range(1, 11))
    follow.add_argument("--target", nargs=2, metavar=("RECORD_ID", "REVISION"))
    follow.add_argument(
        "--via",
        nargs=3,
        action="append",
        default=[],
        metavar=("RECORD_ID", "REVISION", "PAGE"),
        help="Verify an intermediate menu selection, up to three in order",
    )
