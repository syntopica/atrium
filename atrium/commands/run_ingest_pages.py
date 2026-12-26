"""Index the page directories declared by the selected instance."""

import sys
from argparse import Namespace
from pathlib import Path

from atrium.commands.refresh_page_group import refresh_page_group
from atrium.ingest.group_instance_pages import group_instance_pages
from atrium.ingest.indexed_pages import indexed_pages
from atrium.ingest.page_group_ready import page_group_ready
from atrium.state.instance_directory import instance_directory
from atrium.state.record_refresh import record_refresh


def run_ingest_pages(args: Namespace, refresh_stamp: Path) -> int:
    """Preview or refresh each repository with one sweep for all of its page roots."""
    data = instance_directory()
    if data is None:
        print("no instance: set SYNTOPICA_DATA or run inside one", file=sys.stderr)
        return 1
    try:
        groups = group_instance_pages(data)
        inventory = indexed_pages(args.index)
        processed = False
        for group in groups:
            if args.list:
                print(f"{group.provider}: {group.repository}")
                for root in group.directories:
                    print(f"  {root} ({'present' if root.is_dir() else 'missing'})")
            if not page_group_ready(group, pull=args.pull and not args.list):
                continue
            refresh_page_group(
                group,
                data,
                args,
                inventory.get(group.provider, set()),
            )
            processed = True
        if processed and not args.list:
            record_refresh(refresh_stamp)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"ingest-pages: {error}", file=sys.stderr)
        return 1
    return 0
