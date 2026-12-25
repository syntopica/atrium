"""Register the `sync` subcommand on the atrium parser."""

from pathlib import Path

from atrium.cli_parser.sub_parsers import SubParsers
from atrium.commands.positive_limit import positive_limit


def add_sync_parser(subcommands: SubParsers) -> None:
    """Register `sync` and its flags."""
    sync = subcommands.add_parser("sync", help="Send this computer's memory to its server")
    sync.add_argument(
        "--confirm-removal",
        action="store_true",
        help="Allow removing more than a tenth of the server's pages",
    )
    sync.add_argument(
        "--full", action="store_true", help="Compare every record, receive hosted ones again"
    )
    sync.add_argument("--limit", type=positive_limit, help="Most records to send in this pass")
    sync.add_argument(
        "--export",
        type=Path,
        metavar="DIR",
        help="Write what would be sent into a new or empty folder instead of sending it",
    )
