"""Register opt-in local memory commands."""

from atrium.cli_parser.add_backlinks_parser import add_backlinks_parser
from atrium.cli_parser.add_context_plus_parser import add_context_plus_parser
from atrium.cli_parser.add_follow_parser import add_follow_parser
from atrium.cli_parser.add_mistakes_parser import add_mistakes_parser
from atrium.cli_parser.add_reviewed_parser import add_reviewed_parser
from atrium.cli_parser.add_support_parser import add_support_parser
from atrium.cli_parser.add_topics_parser import add_topics_parser
from atrium.cli_parser.sub_parsers import SubParsers


def add_local_reads(subcommands: SubParsers) -> None:
    """Group commands that always use the local admitted index."""
    add_context_plus_parser(subcommands)
    add_mistakes_parser(subcommands)
    add_reviewed_parser(subcommands)
    add_follow_parser(subcommands)
    add_backlinks_parser(subcommands)
    add_support_parser(subcommands)
    add_topics_parser(subcommands)
