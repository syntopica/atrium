"""Register the `review` subcommand on the atrium parser."""

from atrium.cli_parser.sub_parsers import SubParsers


def add_review_parser(subcommands: SubParsers) -> None:
    """Register `review` and its flags."""
    review = subcommands.add_parser(
        "review",
        help="List, accept or withdraw the memories hosted sessions saved",
        description="Run this on the source computer: a decision made on another computer "
        "stays there and never reaches the server. Without a flag, list what waits.",
    )
    action = review.add_mutually_exclusive_group()
    action.add_argument("--accept", nargs="+", metavar="ID", help="Accept these record ids")
    action.add_argument("--withdraw", nargs="+", metavar="ID", help="Withdraw these record ids")
    action.add_argument(
        "--withdraw-key",
        metavar="NAME",
        help="Withdraw every memory this computer holds from the key of that name",
    )
