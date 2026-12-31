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
    command.add_argument("query")
    command.add_argument("--project", type=Path, required=True)
    command.add_argument(
        "--history-chars",
        type=positive_limit,
        required=True,
        help="Extra text budget for displaced history (1 to 2000)",
    )
    command.add_argument("--limit", type=positive_limit, default=8)
    command.add_argument("--max-chars", type=positive_limit, default=16000)
    command.add_argument("--lane", choices=("auto", "words", "substring", "dense"), default="auto")
