"""Register reverse navigation for local indexed notes."""

from atrium.cli_parser.sub_parsers import SubParsers


def add_backlinks_parser(subcommands: SubParsers) -> None:
    """Keep discovery separate from reading a selected source."""
    parser = subcommands.add_parser(
        "backlinks",
        help="Find local note chunks linking to a pinned note",
        description="List incoming Markdown and wiki links in one indexed directory. "
        "Markdown queries and fragments are ignored for lookup. A trailing slash selects index.md. "
        "Use the destination record_id and source_sha256 from evidence. "
        "Follow next_page even on an empty page. To read a source, repeat the "
        "request on the same page with --source and the selected ID and revision.",
    )
    parser.add_argument("record_id", help="Record ID of any chunk in the destination note")
    parser.add_argument("revision", help="Exact indexed revision of the destination note")
    parser.add_argument(
        "--directory",
        required=True,
        help="Indexed source directory without a trailing slash, including subdirectories",
    )
    parser.add_argument(
        "--page", type=int, default=1, help="Page of 256 source chunks, 1 to 64 (default: 1)"
    )
    parser.add_argument(
        "--suggest",
        action="store_true",
        help="Flag English or Spanish setup instructions, requirements, dependencies, attributed findings "
        "and parenthesized evidence or measurement links. "
        "Setup cues include 'Before starting, follow', 'Para empezar, completa' "
        "and linked steps such as 'After installing'. "
        "Returns unreviewed spans in the redacted source chunk. Use --source to check them.",
    )
    parser.add_argument(
        "--source",
        nargs=2,
        metavar=("RECORD_ID", "REVISION"),
        help="Recheck the link and return a bounded source excerpt",
    )
