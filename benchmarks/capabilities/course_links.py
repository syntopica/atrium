"""Replay local links from the English and Spanish lessons in a pinned course."""

import json
import subprocess
from collections import Counter
from contextlib import closing
from pathlib import Path

from atrium.context.link_occurrences import link_occurrences
from atrium.context.resolve_note_link import resolve_note_link
from atrium.ingest.to_note_records import to_note_records
from atrium.reviewed.dependency_span import dependency_span
from atrium.store.open_store import open_store
from atrium.store.write_conversation import write_conversation
from benchmarks.capabilities.course_cases import course_cases


def course_links(repo: Path) -> dict[str, Counter[str]]:
    """Compare indexed destinations with literal paths in the source Git tree."""
    pin = "899f0de456385848e639b37ec639ad6ea097f97a"
    git = ["git", "-C", str(repo)]
    tree = subprocess.check_output([*git, "ls-tree", "-r", "--name-only", pin], text=True)
    paths = set(tree.splitlines())
    report = {}
    for language, prefix in (("en", ""), ("es", "translations/es/")):
        counts = Counter(expected=0, resolved=0, prerequisites=0, detected=0, controls=0, flagged=0)
        report[language] = counts
        setup = (
            {("04", 39), ("17", 83), ("17", 157)}
            if prefix == ""
            else {("04", 39), ("17", 82), ("17", 156)}
        )
        navigation = (
            {("00", 45), ("01", 136), ("02", 203)}
            if prefix == ""
            else {("00", 34), ("01", 137), ("02", 204)}
        )
        with closing(open_store(Path(":memory:"))) as db:
            for path, dest, text, offset, key in course_cases(git, pin, paths, prefix):
                counts["expected"] += 1
                counts["prerequisites"] += key in setup
                counts["controls"] += key in navigation
                note = {"path": dest, "text": "Destination", "sha256": "0" * 64}
                write_conversation(db, dest, list(to_note_records(note)))
                for start, end, candidates in link_occurrences(text, path):
                    if start != offset:
                        continue
                    rows = resolve_note_link(db, "brain", candidates, 1)
                    if rows and rows[0][2] == dest:
                        counts["resolved"] += 1
                        suggested = dependency_span(text, start, end) is not None
                        counts["detected"] += suggested and key in setup
                        counts["flagged"] += suggested and key in navigation
    return report


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="Local generative-ai-for-beginners Git checkout")
    print(json.dumps(course_links(parser.parse_args().repo)))
