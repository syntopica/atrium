"""Dispatch search, context and explicit navigation requests."""

from argparse import ArgumentParser, Namespace
from pathlib import Path

from atrium.commands.run_search import run_search
from atrium.commands.search_lane import search_lane
from atrium.telemetry.append_lane_event import append_lane_event


def run_retrieval_command(args: Namespace, parser: ArgumentParser, state: Path) -> int:
    """Keep model-backed navigation out of ordinary context retrieval."""
    if args.command in {
        "topics",
        "mistakes",
        "reviewed",
        "follow",
        "backlinks",
        "support",
        "context-plus",
    }:
        from atrium.commands.run_local_read import run_local_read

        return run_local_read(args, state)
    if args.command == "navigate":
        from atrium.commands.run_navigate import run_navigate

        return run_navigate(args)
    if args.command == "search":
        lane = search_lane(args)
        append_lane_event(state, "cli.search", lane)
        return run_search(args.index, args.query, args.limit, lane, args.project)
    if args.command == "prepare-context":
        from atrium.context.prepare_context_cli import prepare_context_cli

        return prepare_context_cli(args.index)
    if args.command == "context":
        from atrium.context.run_context_cli import run_context_cli

        try:
            append_lane_event(state, "cli.context", args.lane)
            return run_context_cli(
                args.index, args.query, args.project, args.limit, args.max_chars, args.lane, state
            )
        except ValueError as error:
            parser.error(str(error))
    if args.command == "serve-context":
        from atrium.serve.serve_context import serve_context

        return serve_context(args.index, state, args.interval)
    raise ValueError(f"unknown retrieval command {args.command!r}")
