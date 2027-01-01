"""Measure explicit destination reachability on frozen repository documentation."""

import hashlib
import json
import posixpath
import re
import subprocess
from contextlib import closing
from pathlib import Path
from statistics import quantiles
from time import perf_counter

from atrium.ingest.to_note_records import to_note_records
from atrium.reviewed.follow_link import follow_link
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation
from benchmarks.capabilities.backlink_replay import backlink_replay
from benchmarks.capabilities.path_replay import path_replay
from benchmarks.capabilities.review_plan_replay import review_plan_replay


def repository_links() -> dict[str, int | float]:
    """Use literal relative Markdown paths as labels independent of the link resolver."""
    pin = "c5238f194ef5b871d0471a3d609f659bdfe32daa"
    names = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", pin, "docs"], text=True)
    paths = {name for name in names.splitlines() if name.endswith(".md")}
    chunks = []
    with closing(open_store(Path(":memory:"))) as db:
        for path in sorted(paths):
            raw = subprocess.check_output(["git", "show", f"{pin}:{path}"])
            rows = list(
                to_note_records(
                    {"path": path, "text": raw.decode(), "sha256": hashlib.sha256(raw).hexdigest()}
                )
            )
            write_conversation(db, path, rows)
            chunks.extend(rows)
        expected = found = truncated = first = extra_pages = 0
        times = []
        edges = {}
        for root in chunks:
            targets = {
                posixpath.normpath(posixpath.join(posixpath.dirname(root.conversation_id), dest))
                for dest in re.findall(
                    r"(?<!!)\[[^\]\n]*\]\(([\w./-]+\.md)(?:#[^\s)]*)?\)", root.text
                )
            } & paths
            targets.discard(root.conversation_id)
            edges[root.record_id] = targets
            if not targets:
                continue
            expected += len(targets)
            start = perf_counter()
            result = follow_link(db, root.record_id, root.source_sha256, None)
            times.append((perf_counter() - start) * 1000)
            truncated += int("menu_truncated" in result["warnings"])
            pages = [result]
            while "next_page" in result:
                result = follow_link(
                    db, root.record_id, root.source_sha256, None, page=result["next_page"]
                )
                pages.append(result)
                extra_pages += 1
            for path in sorted(targets):
                for page, menu in enumerate(pages, 1):
                    item = next((x for x in menu["links"] if x["path"] == path), None)
                    if not item:
                        continue
                    hit = follow_link(
                        db,
                        root.record_id,
                        root.source_sha256,
                        [item["record_id"], item["revision"]],
                        page=page,
                    )["evidence"][0]
                    success = int(
                        hit["note_path"] == path and hit["source_sha256"] == item["revision"]
                    )
                    found += success
                    first += success if page == 1 else 0
                    break
        return {
            **review_plan_replay(db, chunks, edges),
            **backlink_replay(db, chunks, edges),
            **path_replay(db, chunks, edges),
            "documents": len(paths),
            "chunks": len(chunks),
            "roots": len(times),
            "expected": expected,
            "read": found,
            "first_page": first,
            "extra_pages": extra_pages,
            "truncated": truncated,
            "menu_p95_ms": round(quantiles(times, n=100, method="inclusive")[94], 3),
        }


if __name__ == "__main__":
    print(json.dumps(repository_links()))
