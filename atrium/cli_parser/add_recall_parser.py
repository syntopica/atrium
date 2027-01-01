"""Register the `recall` subcommand on the atrium parser."""

from pathlib import Path

from atrium.cli_parser.sub_parsers import SubParsers
from atrium.commands.positive_limit import positive_limit


def add_recall_parser(subcommands: SubParsers, archive: Path, refresh_stamp: Path) -> None:
    """Register `recall` and its flags."""
    recall = subcommands.add_parser(
        "recall", help="Render this project's session-start recall block"
    )
    recall.add_argument(
        "--cwd",
        type=Path,
        default=Path.cwd(),
        help="Directory whose project to recall (default: the working directory)",
    )
    recall.add_argument(
        "--limit", type=positive_limit, default=12, help="Maximum results (default: %(default)s)"
    )
    recall.add_argument(
        "--archive", type=Path, default=archive, help="Canonical conversation archive path"
    )
    recall.add_argument(
        "--refresh-stamp",
        type=Path,
        default=refresh_stamp,
        help="Path to the last refresh timestamp",
    )
