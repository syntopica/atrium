"""Score setup hints outside the training courses without a live index."""

import json
from contextlib import closing
from pathlib import Path

from atrium.store.open_store import open_store
from benchmarks.capabilities.installation_cases import installation_cases
from benchmarks.capabilities.lesson_matches import lesson_matches


def installation_replay(parent: Path) -> dict[str, dict[str, list[str]]]:
    """Separate unresolved links, missed prerequisites and incorrectly marked controls."""
    manifest = json.loads(Path(__file__).with_name("installation_cases.json").read_text())
    report = {}
    for repo, config in manifest.items():
        for root in config["roots"]:
            with closing(open_store(Path(":memory:"))) as db:
                pin, labels = installation_cases(db, parent / repo, root, config)
                matches = lesson_matches(db, pin)
                if matches.keys() - labels.keys():
                    raise ValueError("Unexpected installation reference")
                results: dict[str, list[str]] = {}
                for key, (ref, positive) in labels.items():
                    group = "instruction" if positive else "control"
                    outcome = (
                        "missing" if key not in matches else "flagged" if matches[key] else "silent"
                    )
                    results.setdefault(f"{group}_{outcome}", []).append(ref)
                report[f"{repo}/{root}"] = results
    return report


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "parent", type=Path, help="Parent of fastapi and transformers Git checkouts"
    )
    print(json.dumps(installation_replay(parser.parse_args().parent), indent=2))
