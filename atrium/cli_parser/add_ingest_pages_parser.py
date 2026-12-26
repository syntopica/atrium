"""Register the configured page refresh command."""

from atrium.cli_parser.sub_parsers import SubParsers


def add_ingest_pages_parser(subcommands: SubParsers) -> None:
    """Describe the preview, mount update and migration controls."""
    pages = subcommands.add_parser("ingest-pages", help="Index the instance's brain.pages trees")
    pages.add_argument(
        "--list", action="store_true", help="Preview groups and removals without pulling or writing"
    )
    pages.add_argument(
        "--pull", action="store_true", help="Try a fast-forward of each shared repository first"
    )
    pages.add_argument(
        "--allow-shrink",
        action="store_true",
        help="Allow a provider to lose more than a tenth of its pages",
    )
