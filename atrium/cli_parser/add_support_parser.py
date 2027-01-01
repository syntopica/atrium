"""Register the local support command."""

from pathlib import Path

from atrium.cli_parser.sub_parsers import SubParsers


def add_support_parser(subcommands: SubParsers) -> None:
    """Require explicit selectors for support."""
    support = subcommands.add_parser(
        "support",
        help="Check dated passage support and correction impact from reviewed JSON on stdin",
    )
    support.add_argument("--project", type=Path, required=True)
    support.add_argument(
        "--explain",
        metavar="LABEL",
        help="Show one grounded source chain before and after a proposal",
    )
    support.add_argument(
        "--timeline",
        choices=("known", "effective"),
        help="Trace changes for --explain LABEL along one clock, excluding the proposal",
    )
