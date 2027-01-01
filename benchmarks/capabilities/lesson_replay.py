"""Measure setup hints on full English and Spanish lessons in disposable indexes."""

import json
from contextlib import closing
from pathlib import Path

from atrium.store.open_store import open_store
from benchmarks.capabilities.lesson_cases import lesson_cases
from benchmarks.capabilities.lesson_matches import lesson_matches


def lesson_replay(repo: Path) -> dict[str, dict[str, list[str]]]:
    """Separate unavailable links from missed instructions and navigation flags."""
    report = {}
    for language in ("en", "es"):
        with closing(open_store(Path(":memory:"))) as db:
            pin, labels = lesson_cases(db, repo, language)
            matches = lesson_matches(db, pin)
            if matches.keys() - labels.keys():
                raise ValueError("Unexpected link outside the pinned reference set")
            groups: dict[str, list[str]] = {}
            for key, (ref, group) in labels.items():
                result = (
                    "missing" if key not in matches else "flagged" if matches[key] else "silent"
                )
                groups.setdefault(f"{group}_{result}", []).append(ref)
            report[language] = groups
    return report


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="Local AI-Agents-for-Beginners Git checkout")
    print(json.dumps(lesson_replay(parser.parse_args().repo), indent=2))
