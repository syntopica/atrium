"""Register the local review catalog."""

from pathlib import Path

from atrium.cli_parser.sub_parsers import SubParsers


def add_topics_parser(subcommands: SubParsers) -> None:
    """Discover project topics without supplying an exact note path."""
    parser = subcommands.add_parser(
        "topics",
        help="List reviewed project topics without excerpts",
        description="List local project reviews by kind and exact topic. Pass the selected "
        "note and review_revision to reviewed. Follow next_page when present. "
        "A warning means the search was incomplete.",
    )
    parser.add_argument(
        "--project",
        type=Path,
        required=True,
        help="Directory inside the project to use for this request",
    )
    parser.add_argument("--directory", required=True, help="Indexed review directory")
    parser.add_argument(
        "--page", type=int, default=1, help="Review directory page, 1 to 64 (default: 1)"
    )
