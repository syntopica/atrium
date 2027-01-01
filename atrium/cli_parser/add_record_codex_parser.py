"""Register the active agent's project checkpoint."""

from atrium.cli_parser.sub_parsers import SubParsers


def add_record_codex_parser(subcommands: SubParsers) -> None:
    """Require explicit project scope for the current thread."""
    command = subcommands.add_parser(
        "record-codex",
        help="Save a decision from the active Codex thread for the next synthesis import",
        description="Requires CODEX_THREAD_ID and JSON on stdin with title and summary. "
        "Optional facts and open_ends are lists of strings. No transcript or model call.",
    )
    command.add_argument(
        "--project",
        required=True,
        metavar="DIR",
        help="Directory inside the project to use for this request",
    )
