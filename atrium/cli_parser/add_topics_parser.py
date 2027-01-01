"""Register the local review catalog."""

from pathlib import Path

from atrium.cli_parser.sub_parsers import SubParsers


def add_topics_parser(subcommands: SubParsers) -> None:
    """Discover project topics without supplying an exact note path."""
    parser = subcommands.add_parser("topics", help="List reviewed project topics without excerpts")
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--directory", required=True, help="Indexed review directory")
    parser.add_argument("--page", type=int, default=1)
