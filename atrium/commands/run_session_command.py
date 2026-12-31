"""Dispatch session checkpoints to the matching recording protocol."""

from argparse import Namespace
from pathlib import Path

from atrium.synthesize.default_registry import default_registry


def run_session_command(args: Namespace, state: Path) -> int:
    """Keep the session-specific dependencies off the search path."""
    if args.command == "session-stop":
        from atrium.session.run_session_stop_cli import run_session_stop_cli

        return run_session_stop_cli()
    if args.command == "record-session":
        from atrium.session.run_record_session_cli import run_record_session_cli

        return run_record_session_cli(
            args.checkpoint, default_registry(), state, nothing_durable=args.nothing_durable
        )
    if args.command == "record-codex":
        from atrium.session.run_record_codex_cli import run_record_codex_cli

        return run_record_codex_cli(args.project, default_registry())
    raise ValueError(f"Unknown session command: {args.command}")
