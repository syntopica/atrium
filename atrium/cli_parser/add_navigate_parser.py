"""Register the explicit deep navigation command."""

from pathlib import Path

from atrium.cli_parser.sub_parsers import SubParsers


def add_navigate_parser(subcommands: SubParsers) -> None:
    """Require the caller to choose the external provider before sending any data."""
    command = subcommands.add_parser("navigate", help="Rank curated notes using an external model")
    command.add_argument("query", help="Question or terms to retrieve")
    command.add_argument("--project", type=Path, help="Use this project's name as a ranking hint")
    command.add_argument(
        "--provider",
        choices=("agy",),
        required=True,
        help="Send the redacted question and curated page summaries and outlines to agy",
    )
    command.add_argument(
        "--thorough", action="store_true", help="Use ATRIUM_NAVIGATE_THOROUGH_MODEL"
    )
    command.add_argument("--json", action="store_true", help="Return ranked pages as JSON")
