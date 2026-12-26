"""The `review` handler of the atrium CLI."""

import sys
from argparse import Namespace

from atrium.review.accept_memories import accept_memories
from atrium.review.decision_lock import decision_lock
from atrium.review.hosted_records import hosted_records
from atrium.review.pending_memories import pending_memories
from atrium.review.print_pending import print_pending
from atrium.review.withdraw_memories import withdraw_memories
from atrium.synthesize.default_registry import default_registry


def run_review(args: Namespace) -> int:
    """List the pending hosted memories, or accept or withdraw some; exit 2 changes nothing."""
    hosted = hosted_records(default_registry())
    ids = args.accept or args.withdraw
    if args.withdraw_key is not None:
        ids = [i for i, r in hosted.items() if r["writer"]["name"] == args.withdraw_key]
    elif ids is None:
        print_pending(pending_memories(hosted))
        return 0
    unknown = sorted(set(ids) - set(hosted))
    if unknown:
        print(f"review: not a hosted memory here: {', '.join(unknown)}", file=sys.stderr)
        return 2
    apply = accept_memories if args.accept else withdraw_memories
    memories = {record_id: hosted[record_id] for record_id in ids}
    with decision_lock(default_registry().parent):
        indexed = apply(args.index, memories) if memories else True
    print(f"{'accepted' if args.accept else 'withdrew'} {len(memories)} hosted memories")
    if not indexed:
        print("the index is busy: the next ingest applies the decision to it")
    return 0
