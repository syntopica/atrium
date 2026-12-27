"""The `status` handler of the atrium CLI: lane use or instance status."""

import sys
from argparse import ArgumentParser, Namespace
from pathlib import Path

from atrium.commands.run_status import run_status
from atrium.doctor.memory_server_health import memory_server_health
from atrium.telemetry.run_lane_status import run_lane_status


def run_status_command(args: Namespace, parser: ArgumentParser, state: Path) -> int:
    """Report lane use with `--lanes`, the instance's status without it."""
    if args.generation_only:
        from atrium.store.index_generation import index_generation

        if args.lanes or args.publish or args.coverage or args.json:
            parser.error("--generation-only cannot be combined with other output modes")
        generation = index_generation(args.index)
        if generation:
            print(generation)
        return 0
    if args.lanes:
        if not 1 <= args.days <= 365:  # noqa: PLR2004 -- documented retention window
            parser.error("--days must be between 1 and 365")
        return run_lane_status(state, args.days, args.json)
    if not args.index.exists():
        # A computer that asks a memory server keeps no index; JSON readers want an index's figures.
        server = None if args.json or args.publish else memory_server_health(state)
        if server is not None:
            print(f"this computer keeps no index; {server.summary}")
            return 0 if server.severity == "ok" else 1
        print(f"no index at {args.index}; run `atrium ingest` first", file=sys.stderr)
        return 1
    return run_status(
        args.index,
        args.archive,
        args.refresh_stamp,
        args.synthesis_registry,
        coverage=args.coverage,
        publish=state if args.publish else None,
        as_json=args.json,
    )
