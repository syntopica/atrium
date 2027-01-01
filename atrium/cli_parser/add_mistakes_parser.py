"""Register opt-in local search over reviewed failures."""

from pathlib import Path

from atrium.cli_parser.sub_parsers import SubParsers


def add_mistakes_parser(subcommands: SubParsers) -> None:
    """Keep the failure phrase out of command arguments."""
    parser = subcommands.add_parser(
        "mistakes", help="Find reviewed project procedures by a failure phrase from stdin"
    )
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument(
        "--directory", required=True, help="Indexed review directory, including subdirectories"
    )
    parser.add_argument("--page", type=int, default=1)
