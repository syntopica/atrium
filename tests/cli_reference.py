"""Render the complete command tree without invoking any command handler."""

import argparse
from pathlib import Path

from atrium.cli_parser.build_parser import build_parser


def cli_reference() -> str:
    """Include nested menus, usage, mutually exclusive arguments and stdin contracts."""
    root = build_parser(Path(), Path("archive"), Path("stamp"), None)
    pending = [root]
    sections = []
    while pending:
        parser = pending.pop()
        for action in parser._actions:
            if isinstance(action, argparse._SubParsersAction):
                pending.extend(reversed(list(action.choices.values())))
            elif not action.help:
                raise ValueError(f"Missing help for {parser.prog} {action.dest}")
        if parser is not root and not parser.description:
            raise ValueError(f"Missing description for {parser.prog}")
        sections.append(f"## {parser.prog}\n\n```text\n{parser.format_help().rstrip()}\n```")
    return "\n\n".join(sections) + "\n"


if __name__ == "__main__":
    import os

    os.environ.update(COLUMNS="96", NO_COLOR="1")
    print(cli_reference(), end="")
