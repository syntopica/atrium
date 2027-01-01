"""Register the `connect` subcommand on the atrium parser."""

from atrium.cli_parser.sub_parsers import SubParsers


def add_connect_parser(subcommands: SubParsers) -> None:
    """Register `connect`; the key has no flag, so it never reaches a process list."""
    connect = subcommands.add_parser(
        "connect",
        help="Remember a memory server; the key is read from standard input, "
        "or taken from ATRIUM_SERVER_KEY and not stored",
    )
    connect.add_argument("url", help="Base URL of the memory server")
    connect.add_argument(
        "--pages",
        action="append",
        default=[],
        metavar="PROVIDER=DIR",
        help="Folder of a note provider whose pages this computer sends; repeatable",
    )
