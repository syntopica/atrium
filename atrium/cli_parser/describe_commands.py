"""Carry each menu summary into the corresponding command help."""

import argparse


def describe_commands(parser: argparse.ArgumentParser) -> None:
    """Keep dedicated stdin contracts intact, including those on nested commands."""
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for entry in action._choices_actions:
                child = action.choices[entry.dest]
                if not child.description:
                    child.description = entry.help
                describe_commands(child)
