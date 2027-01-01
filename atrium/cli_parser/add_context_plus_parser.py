"""Register the explicit local context experiment."""

from pathlib import Path

from atrium.cli_parser.sub_parsers import SubParsers
from atrium.commands.positive_limit import positive_limit


def add_context_plus_parser(subcommands: SubParsers) -> None:
    """Require the project and an explicit allowance for one extra result."""
    command = subcommands.add_parser(
        "context-plus",
        help="Retrieve local context and separately show one scored conversation displaced by links",
    )
    command.add_argument("query", help="Question or terms to retrieve")
    command.add_argument(
        "--project",
        type=Path,
        required=True,
        help="Directory inside the project to use for this request",
    )
    command.add_argument(
        "--history-chars",
        type=positive_limit,
        required=True,
        help="Extra text budget for displaced history (1 to 2000)",
    )
    command.add_argument(
        "--limit", type=positive_limit, default=8, help="Maximum results (default: %(default)s)"
    )
    command.add_argument(
        "--max-chars",
        type=positive_limit,
        default=16000,
        help="Character budget for evidence (default: %(default)s)",
    )
    command.add_argument(
        "--lane",
        choices=("auto", "words", "substring", "dense"),
        default="auto",
        help="Choose automatic ranking, whole words, substrings or semantic similarity (default: auto)",
    )
