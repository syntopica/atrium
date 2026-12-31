"""Check reviewed transfer on a separate CSV export and a different dialect."""

import csv
from hashlib import sha256

from benchmarks.capabilities.attempt import Attempt
from benchmarks.capabilities.proposal import proposal
from benchmarks.inspector.passage import Passage


def procedure_trial() -> dict[str, object]:
    """Use real CSV parses as checks, with no executable actions from retrieved text."""
    training = '1;"East, West"'
    trials: list[Attempt] = []
    for separator in (";", ","):
        passed = next(csv.reader([training], delimiter=separator)) == ["1", "East, West"]
        evidence = f"Separator {separator} produced the expected two fields: {passed}"
        citation = Passage(
            f"trial{len(trials)}", sha256(evidence.encode()).hexdigest(), 0, len(evidence)
        )
        trials.append(
            Attempt(
                citation,
                "blue",
                "semicolon export",
                separator,
                "two expected fields",
                passed,
                True,
                "assistant",
            )
        )
    admitted = {t.citation for t in trials}
    proposal_pair = proposal(tuple(trials), admitted, "blue", "semicolon export")
    if proposal_pair is None:
        raise ValueError("No complete proposal")
    held_out = '9;"South; Dock"'
    expected = ["9", "South; Dock"]
    return {
        "last_trial_passed": next(csv.reader([held_out], delimiter=trials[-1].action)) == expected,
        "proposal_passed": next(csv.reader([held_out], delimiter=proposal_pair[0].action))
        == expected,
        "stopped": sum(
            proposal(tuple(trials), admitted, *scope) is None
            for scope in (("blue", "tab export"), ("red", "semicolon export"))
        ),
        "citations": [t.citation.record_id + "@" + t.citation.revision for t in proposal_pair],
    }
