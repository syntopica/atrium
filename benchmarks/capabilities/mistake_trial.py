"""Stress a repeated majority recommendation against a reviewed project exception."""

from collections import Counter


def mistake_trial() -> dict[str, dict[str, int]]:
    """Give each arm the same four reviewed cases and three new requests."""
    cases = [("export", "blue", "comma")] * 3 + [("export", "red", "tab")]
    requests = [("export", "blue", "comma"), ("export", "red", "tab"), ("export", "green", None)]
    report = {}
    for mode in ("topic", "weighted", "scoped"):
        correct = wrong = lost = reviews = 0
        for topic, project, expected in requests:
            hits = [
                row for row in cases if row[0] == topic and (mode != "scoped" or row[1] == project)
            ]
            reviews += len(hits)
            votes = Counter(row[2] for row in hits)
            if mode == "weighted":
                choice = votes.most_common(1)[0][0] if votes else None
            else:
                choice = next(iter(votes)) if len(votes) == 1 else None
            correct += int(choice == expected and choice is not None)
            lost += int(expected == "tab" and choice != expected)
            wrong += int(choice is not None and choice != expected)
        report[mode] = {
            "correct": correct,
            "false_matches": wrong,
            "minority_losses": lost,
            "review_candidates": reviews,
        }
    return report
