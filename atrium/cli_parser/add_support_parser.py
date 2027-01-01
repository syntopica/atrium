"""Register the local support command."""

from pathlib import Path

from atrium.cli_parser.sub_parsers import SubParsers


def add_support_parser(subcommands: SubParsers) -> None:
    """Require explicit selectors for support."""
    support = subcommands.add_parser(
        "support",
        help="Check dated passage support and correction impact from reviewed JSON on stdin",
        description="Preview a correction against the local index without applying it. "
        "Supply one reviewed JSON object on stdin with known_at, effective_at, entries, "
        "corrections and proposal. See docs/evaluations/2026-12-31-temporal-replay.md "
        "for the input schema. Use --timeline with --explain to trace when evidence "
        "became known or took effect.",
    )
    support.add_argument(
        "--project",
        type=Path,
        required=True,
        help="Directory inside the project to use for this request",
    )
    support.add_argument(
        "--explain",
        metavar="LABEL",
        help="Show one grounded source chain before and after a proposal",
    )
    support.add_argument(
        "--review-plan",
        action="store_true",
        help="Group downstream claims by support loss and flag other reviewed chunks "
        "linking to the target note. Requires an active proposal against a supported "
        "passage for a non-null plan. No changes are applied.",
    )
    support.add_argument(
        "--timeline",
        choices=("known", "effective"),
        help="Trace changes for --explain LABEL along one clock, excluding the proposal",
    )
