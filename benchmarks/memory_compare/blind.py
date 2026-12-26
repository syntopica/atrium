"""Offline CLI for blinded review and subsequent paired scoring."""

import argparse
import os
import sys
from pathlib import Path

from benchmarks.memory_compare.block_network import block_network


def main() -> None:
    """Never print question text, source identity, a judgment or a passage."""
    parser = argparse.ArgumentParser()
    actions = parser.add_subparsers(dest="action", required=True)
    pool = actions.add_parser("pool", help="Create a review sheet for an independent judge")
    pool.add_argument("directory", type=Path)
    for action in ("score", "verify"):
        command = actions.add_parser(action, help=f"Validate the marked copy and {action} the run")
        command.add_argument("directory", type=Path)
        command.add_argument("judgments", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    sys.addaudithook(block_network)
    if args.action == "pool":
        from benchmarks.memory_compare.blind_pool import blind_pool

        print(f"{blind_pool(args.directory)} passages ready in review.json")
    else:
        from benchmarks.memory_compare.score_blind import score_blind

        result = score_blind(args.directory, args.judgments, verify=args.action == "verify")
        print(f"{result['questions']} questions checked against blind_summary.json")


if __name__ == "__main__":
    main()
